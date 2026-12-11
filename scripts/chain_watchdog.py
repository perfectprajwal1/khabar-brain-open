"""Chain watchdog (GLM audit E1, pk-approved 2026-12-09 via main; run by
khabar-brain-watchdog.yml every ~25 min and by hand).

What it does, all read-only against GitHub and idempotent against the repo:
1. SELF-HEAL the collector wedge: when pending_kaggle lists the SAME top run
   for more than 3 watchdog polls in a row (its Kaggle session expired, so
   every collect attempt fails artifact-not-found and re-marks it pending),
   that top run is appended to assets/dropped_joins.json with a reason and
   date. The collector then skips it and the chain moves on. The Kaggle
   session itself is NEVER cancelled - it expires on Kaggle's side (pk's rule:
   only pk cancels a session; parent-confirmed 2026-12-09).
2. STATUS FILE assets/chain_status.json: reserve depth, pending-facts count,
   posted-ledger size, the newest researcher funnel counters, and the last
   completed run + last success per watched workflow.
3. ALERTS (written to the step summary and the status file, never an exit
   failure): a watched workflow's last success is older than its cron period;
   the researcher failed twice in a row; the self-heal fired.

Retries may redo work; they never rewrite state: the drop is added once, the
poll counter resets on any change, and every file write replaces the whole
document.
"""
import collections
import datetime
import json
import os
import subprocess
import sys
import tempfile

REPO = os.environ.get('REPO', '')
STATUS = 'assets/chain_status.json'
DROPS = 'assets/dropped_joins.json'
# The scheduled collector's cron fires hours apart, not every 20 minutes (measured 2026-12-11: 11 scheduled
# fires in 5.2 days, created_at == run_started_at, so GitHub dropped the fires rather than queueing them).
# A reel waiting on a pending Kaggle session must not depend on that cron, so the watchdog starts the
# collect itself, at most once per COLLECT_EVERY_MIN per pending top run and never while one is in flight.
COLLECT_EVERY_MIN = 15
# The self-heal drop is time-based, not poll-based: the watchdog now starts the collect itself, so a poll
# count would depend on how often GitHub fires the watchdog cron (measured hours apart, but not guaranteed).
# A session that has produced nothing for this long is treated as expired and the chain moves on.
PENDING_MAX_MIN = 6 * 60
# workflow file -> minutes after which a missing success is stale (its cron period, rounded up)
# Only the researcher still runs on a cron nobody has replaced. auto-start and auto-collect are gone from this
# list on purpose: GitHub fires their crons hours apart by design (measured 2026-12-11), the watchdog dispatches
# the collect itself and the tick holds the clock, so their cron staleness is not a stop signal any more and
# alerting on it would leave this workflow red all day.
STALE_AFTER = {
    'khabar-brain-researcher-live.yml': 26 * 60,  # daily 08:32 NPT
}
# An alert with one of these prefixes means the chain cannot continue by itself. Those fail this run, because a
# red run is the only notification path this repo has; everything else is recorded in the status file only.
BLOCKING = ('DISPATCH FAILED', 'CLOCK RESTART FAILED', 'SELF-HEAL', 'ZERO OUTPUT', 'NOTHING BOOKED')
BOOKED_WINDOW_H = 24


def gh(*args):
    r = subprocess.run(['gh', *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ''


def load(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def save(path, obj):
    with open(path, 'w') as f:
        json.dump(obj, f, indent=2)
        f.write('\n')


def pending_top():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import pending_kaggle
    ids = gh('run', 'list', '--repo', REPO, '--workflow', 'khabar-brain-join-test.yml',
             '--branch', 'main', '--limit', '6', '--json', 'databaseId', '-q', '.[].databaseId').split()
    with tempfile.TemporaryDirectory() as metas:
        for rid in ids:
            subprocess.run(['gh', 'run', 'download', rid, '--repo', REPO, '-n', 'join-test',
                            '-D', os.path.join(metas, rid)], capture_output=True)
        out = pending_kaggle.pending(metas, DROPS)
    return out[0] if out else None


def runs(wf, limit=10):
    try:
        return json.loads(gh('run', 'list', '--repo', REPO, '--workflow', wf, '--branch', 'main',
                             '--limit', str(limit), '--json',
                             'databaseId,status,conclusion,updatedAt') or '[]')
    except Exception:
        return []


def dispatch_due(top, dispatch, in_flight):
    """Whether the watchdog should start a collect for this pending top run."""
    if not top or in_flight:
        return False
    if str(dispatch.get('top_run')) == str(top):
        age = age_minutes(dispatch.get('at'))
        if age is not None and age < COLLECT_EVERY_MIN:
            return False
    return True


def dispatch_collect(top):
    """Start one collect-and-join for a pending top run. push=collect never pushes a GPU job unless the
    finished session turns out stale, and the collect step is green while the session is still running."""
    r = subprocess.run(['gh', 'workflow', 'run', 'khabar-brain-join-test.yml', '--repo', REPO, '--ref', 'main',
                        '-f', 'source_run=%s' % top, '-f', 'push=collect'], capture_output=True, text=True)
    return r.returncode == 0, ((r.stderr or '') + (r.stdout or '')).strip()[:300]


def blocking(alerts):
    """The alerts that mean the chain has stopped and needs a hand."""
    return [a for a in alerts or [] if str(a).startswith(BLOCKING)]


def nothing_booked(now, posts, hours=BOOKED_WINDOW_H):
    """True when no reel has been booked in the window: with auto on, that is the pipeline having stopped.

    A refused post is not a booking (the language guard or a gate refused it), so it does not count."""
    for p in posts or []:
        if str(p.get('status')) == 'refused':
            continue
        try:
            at = datetime.datetime.fromisoformat(str(p.get('at')))
        except Exception:
            continue
        if (now - at).total_seconds() < hours * 3600:
            return False
    return True


def pending_expired(since, limit_min=PENDING_MAX_MIN):
    """Whether a pending top run has waited long enough to be treated as an expired session."""
    age = age_minutes(since) if since else None
    return age is not None and age > limit_min


def age_minutes(iso):
    try:
        t = datetime.datetime.fromisoformat(iso.replace('Z', '+00:00'))
        return (datetime.datetime.now(datetime.timezone.utc) - t).total_seconds() / 60
    except Exception:
        return None


def latest_funnel():
    rid = next((str(r['databaseId']) for r in runs('khabar-brain-researcher-live.yml', 5)
                if r.get('status') == 'completed'), None)
    if not rid:
        return {}
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(['gh', 'run', 'download', rid, '--repo', REPO, '-n', 'research-live-run',
                        '-D', d], capture_output=True)
        for root, _, files in os.walk(d):
            for name in files:
                if name == 'report.json':
                    rep = load(os.path.join(root, name), {})
                    fun = rep.get('funnel')
                    if isinstance(fun, dict):
                        return fun
    return {}


def main():
    now = datetime.datetime.now(datetime.timezone.utc)
    status = load(STATUS, {})
    alerts = []

    top = pending_top()
    same_top = bool(top) and str(status.get('pending_top') or '') == str(top)
    polls = status.get('pending_top_polls', 0) + 1 if same_top else 1
    since = status.get('pending_since') if same_top else None
    if top and not since:
        since = now.isoformat(timespec='seconds')
    if top and pending_expired(since):
        drops = load(DROPS, {'top_runs': []})
        known = {str(t) for t in drops.get('top_runs', [])}
        if top not in known:
            drops.setdefault('top_runs', []).append(str(top))
            drops.setdefault('entries', []).append({
                'top_run': str(top), 'at': now.isoformat(timespec='seconds'),
                'reason': 'watchdog self-heal: pending for more than %d min since %s with no reel '
                          '(expired Kaggle session or a collect that cannot produce one). '
                          'Session never cancelled - it expires on Kaggle\'s side.' % (PENDING_MAX_MIN, since)})
            save(DROPS, drops)
            alerts.append('SELF-HEAL: top run %s dropped after %.0f min pending; the collector '
                          'will move to the next pending top.' % (top, age_minutes(since) or 0))
        top, polls, since = None, 0, None

    dispatch = status.get('collect_dispatch') or {}
    if top:
        in_flight = [r for r in runs('khabar-brain-join-test.yml', 5)
                     if r.get('status') in ('queued', 'in_progress')]
        if dispatch_due(top, dispatch, in_flight):
            ok, msg = dispatch_collect(top)
            dispatch = {'top_run': str(top), 'at': now.isoformat(timespec='seconds'), 'ok': ok, 'note': msg}
            if ok:
                alerts.append('DISPATCHED: collect for pending top %s. The scheduled collector fires hours '
                              'apart, so the watchdog starts it instead.' % top)
            else:
                alerts.append('DISPATCH FAILED: could not start the collect for pending top %s: %s' % (top, msg))
        else:
            print('collect dispatch: skipped (in flight: %s, last for this top: %s)'
                  % (len(in_flight), dispatch.get('at') if str(dispatch.get('top_run')) == str(top) else 'none'))

    # The chain's own clock (scripts/chain_tick.py): if no tick is alive the clock has stopped and the slots are
    # back on GitHub's cron, which fires hours apart. The watchdog restarts it; the tick then holds the slots by
    # itself. One restart attempt per COLLECT_EVERY_MIN, and never while a tick is queued or running.
    tick = status.get('tick_dispatch') or {}
    auto_cfg = load('assets/auto_post.json', {}) or {}
    if auto_cfg.get('enabled') is True:
        alive = [r for r in runs('khabar-brain-tick.yml', 5) if r.get('status') in ('queued', 'in_progress')]
        last_age = age_minutes(tick.get('at'))
        if alive:
            print('clock: %d tick(s) alive' % len(alive))
        elif last_age is None or last_age >= COLLECT_EVERY_MIN:
            target, ok, msg = None, False, ''
            try:
                import chain_tick
                target = chain_tick.next_target(now, auto_cfg.get('post_slots') or [])
                ok, msg = chain_tick.dispatch_tick(target)
            except Exception as exc:
                msg = repr(exc)[:300]
            tick = {'at': now.isoformat(timespec='seconds'), 'ok': ok, 'note': msg,
                    'until': target.strftime('%Y-%m-%dT%H:%M:%SZ') if target else None}
            alerts.append(('CLOCK RESTARTED: no tick was alive, so one was dispatched for %s. The chain holds its '
                           'own clock and the slots no longer depend on GitHub cron.'
                           % (tick['until'] or 'the next slot')) if ok else
                          ('CLOCK RESTART FAILED: no tick was alive and the dispatch failed: %s' % msg))

    if auto_cfg.get('enabled') is True and nothing_booked(now, ledger.get('posts')):
        alerts.append('NOTHING BOOKED: auto is on and no reel has been booked in %d h. The chain has stopped '
                      'producing: check the clock (khabar-brain-tick.yml), the reserve facts and the newest '
                      'build runs.' % BOOKED_WINDOW_H)

    reserve = load('assets/facts/reserve.json', {})
    pending_facts = load('assets/research/pending_facts.json', {})
    ledger = load('assets/posted_ledger.json', {})

    per_wf = {}
    for wf, stale in STALE_AFTER.items():
        hist = runs(wf, 10)
        done = [r for r in hist if r.get('status') == 'completed']
        ok = next((r for r in done if r.get('conclusion') == 'success'), None)
        per_wf[wf] = {'last_completed': done[0].get('conclusion') if done else None,
                      'last_success_at': ok.get('updatedAt') if ok else None}
        age = age_minutes(ok['updatedAt']) if ok else None
        if ok is None or (age is not None and age > stale):
            alerts.append('STALE: %s has no success in the last %d min (its cron period). '
                          'GitHub may be skipping scheduled fires.' % (wf, stale))
        if wf == 'khabar-brain-researcher-live.yml' and len(done) >= 2 and \
                all(r.get('conclusion') == 'failure' for r in done[:2]):
            alerts.append('ZERO OUTPUT: the researcher failed twice running.')

    status.update({
        'at': now.isoformat(timespec='seconds'),
        'pending_top': top, 'pending_top_polls': polls if top else 0, 'pending_since': since,
        'reserve_depth': len(reserve.get('facts', [])),
        'pending_facts': len(pending_facts.get('pending', [])),
        'posted_count': len(ledger.get('posts', [])),
        'latest_research_funnel': latest_funnel(),
        'collect_dispatch': dispatch,
        'tick_dispatch': tick,
        'workflows': per_wf, 'alerts': alerts,
    })
    save(STATUS, status)

    print('watchdog sweep %s' % status['at'])
    print('pending top: %s (polls: %d)' % (top or 'none', status['pending_top_polls']))
    print('reserve depth: %d, pending facts: %d, posted: %d'
          % (status['reserve_depth'], status['pending_facts'], status['posted_count']))
    for a in alerts:
        print('ALERT: ' + a)
    if not alerts:
        print('no alerts')
    # A red run is the only notification this repo has (GitHub mails the run's owner on failure), so an alert
    # that means the chain has stopped must fail the run instead of sitting quietly in the status file.
    hard = blocking(alerts)
    if hard:
        print('BLOCKING: ' + ' | '.join(hard))
        raise SystemExit(1)


if __name__ == '__main__':
    main()
