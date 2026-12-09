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
MAX_POLLS = 3
# workflow file -> minutes after which a missing success is stale (its cron period, rounded up)
STALE_AFTER = {
    'khabar-brain-researcher-live.yml': 26 * 60,  # daily 08:32 NPT
    'khabar-brain-auto-start.yml': 3 * 60,        # every 2 h
    'khabar-brain-auto-collect.yml': 90,          # every 20 min
}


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
    polls = status.get('pending_top_polls', 0) + 1 if top and top == status.get('pending_top') else 1
    if top and polls > MAX_POLLS:
        drops = load(DROPS, {'top_runs': []})
        known = {str(t) for t in drops.get('top_runs', [])}
        if top not in known:
            drops.setdefault('top_runs', []).append(str(top))
            drops.setdefault('entries', []).append({
                'top_run': str(top), 'at': now.isoformat(timespec='seconds'),
                'reason': 'watchdog self-heal: pending for more than %d consecutive polls '
                          '(expired Kaggle session; collect kept failing artifact-not-found). '
                          'Session never cancelled - it expires on Kaggle\'s side.' % MAX_POLLS})
            save(DROPS, drops)
            alerts.append('SELF-HEAL: top run %s dropped after %d stuck polls; the collector '
                          'will move to the next pending top.' % (top, polls))
        top, polls = None, 0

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
        'pending_top': top, 'pending_top_polls': polls if top else 0,
        'reserve_depth': len(reserve.get('facts', [])),
        'pending_facts': len(pending_facts.get('pending', [])),
        'posted_count': len(ledger.get('posts', [])),
        'latest_research_funnel': latest_funnel(),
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


if __name__ == '__main__':
    main()
