"""The chain's own clock, inside Actions (main 2026-12-11).

GitHub's scheduled workflows are best-effort and this repo gets a fraction of them: the collector's
20-minute cron fired 11 times in 5.2 days and auto-start's 2-hour cron about twice a day, so a build
started only when a fire happened to land before a slot. A workflow_dispatch is not throttled, and a
GitHub-hosted job may run for 6 hours (docs: Actions limits), so the chain can hold its own clock:

  tick(until): sleep to `until`, arm the tick for the next slot, then dispatch the guarded build.

A gap longer than one job can sleep is covered by a hop: sleep MAX_SLEEP_MIN, then dispatch the same
target again. The longest gap here is 11.5 h (20:00 to 07:30), so a hop covers it in three jobs. The
next slot is armed BEFORE the build is dispatched, so a failed build cannot stop the clock, and a failed
tick arms itself again. The chain watchdog restarts the clock if it ever stops.

Standard GitHub-hosted runners are free in public repositories, so the sleeping jobs cost nothing.
The tick never touches Kaggle and never posts: it starts khabar-brain-auto-start.yml, which keeps every
guard it already has (auto on, one chain run at a time, no pending Kaggle session, daily post cap,
retry cap).
"""
import datetime
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import post_slots

REPO = 'perfectprajwal1/khabar-brain-open'
CONFIG = 'assets/auto_post.json'
LEDGER = 'assets/posted_ledger.json'
# A build needs about 1.5 to 2.5 h from dispatch to the Buffer booking (measured: bookings landed 35 to
# 80 minutes before their slot, and the top -> join -> gate chain ran 1.5 to 2.5 h before that).
LEAD_MIN = 180
# A GitHub-hosted job is terminated at 6 h. 5 h of sleeping leaves room for setup and the dispatch.
MAX_SLEEP_MIN = 300


def next_target(now, slots, lead_min=LEAD_MIN, holds=None):
    """When the next build should start: the next posting slot minus the lead, strictly after now.

    A slot whose lead has already passed is skipped, because a build started now would land after it."""
    holds = _holds() if holds is None else holds
    if not post_slots.parse(slots):
        # pk 2026-12-12 via main ("No time limit anytime can post"): there are no slots to aim a build at any more, so
        # the clock paces builds instead of chasing a slot. One hour keeps the tick alive and bounded; auto-start's own
        # guards (auto_post, a chain run already active, a pending Kaggle session, the daily cap) still decide whether a
        # build actually starts, so this cannot turn into a build loop.
        return now + datetime.timedelta(minutes=60)
    slot = post_slots.next_slot(now, slots)
    for _ in range(8):
        candidate = slot - datetime.timedelta(minutes=lead_min)
        if slot_held(slot, holds):
            slot = post_slots.next_slot(slot, slots)
            continue
        if candidate > now:
            return candidate
        slot = post_slots.next_slot(slot, slots)
    raise AssertionError('no slot found ahead')


def plan(now, until, max_sleep=MAX_SLEEP_MIN):
    """What this tick does: sleep then build, or sleep the maximum then hand the same target on."""
    remaining = int((until - now).total_seconds())
    if remaining <= 0:
        return {'action': 'build', 'sleep': 0, 'remaining': remaining}
    if remaining <= max_sleep * 60:
        return {'action': 'build', 'sleep': remaining, 'remaining': remaining}
    return {'action': 'hop', 'sleep': max_sleep * 60, 'remaining': remaining}


def _gh(*args, attempts=3):
    last = ''
    for i in range(attempts):
        r = subprocess.run(['gh', *args], capture_output=True, text=True)
        if r.returncode == 0:
            return True, (r.stdout or '').strip()[:200]
        last = ((r.stderr or '') + (r.stdout or '')).strip()[:300]
        time.sleep(15 * (i + 1))
    return False, last


def dispatch_tick(until):
    return _gh('workflow', 'run', 'khabar-brain-tick.yml', '--repo', REPO, '--ref', 'main',
               '-f', 'until=%s' % until.strftime('%Y-%m-%dT%H:%M:%SZ'))


def _gh_raw(*args):
    """gh output untrimmed, for the JSON lists that _gh would cut at 200 characters."""
    r = subprocess.run(['gh', *args], capture_output=True, text=True)
    if r.returncode == 0:
        return True, (r.stdout or '')
    return False, ((r.stderr or '') + (r.stdout or '')).strip()[:300]


def tick_runs(limit=10):
    """The newest tick runs as gh reports them, or None when the list cannot be read."""
    ok, out = _gh_raw('run', 'list', '--repo', REPO, '--workflow', 'khabar-brain-tick.yml',
                      '--limit', str(limit), '--json', 'status,databaseId')
    if not ok:
        return None
    try:
        return json.loads(out or '[]')
    except ValueError:
        return None


def live_others(runs, self_id):
    """Ticks other than this one that are still queued or running.

    2026-12-11: this used to count only runs created after this one. That made every freshly started tick the
    newest run in the list, so each one armed another and the clock spawned a tick every 15 seconds until 21
    were alive. Any other live tick is now a reason not to arm: the clock holds exactly one tick at a time.
    """
    out = []
    for r in runs or []:
        if r.get('status') not in ('queued', 'in_progress'):
            continue
        if self_id and str(r.get('databaseId')) == str(self_id):
            continue
        out.append(r)
    return out


def needs_arm(runs, self_id):
    """Whether to dispatch a tick. An unreadable list arms one: a spare tick is cheaper than a dead clock."""
    if runs is None:
        return True
    return not live_others(runs, self_id)


def successor_target(until, slots):
    """The build time of the slot after the one this tick is aiming at."""
    return next_target(until + datetime.timedelta(seconds=1), slots)


def ensure_successor(until, self_id=None, runs=None):
    """Arm the clock's next link, once, at the moment this tick acts.

    It is armed before the build is dispatched, so a build that fails cannot stop the clock. It is not armed
    before the sleep: a tick that armed on start made the clock hold two ticks, then four, and the chain grew
    without limit (2026-12-11). A tick that dies before acting is covered by the always() net in the workflow.
    """
    target = successor_target(until, _slots())
    seen = tick_runs() if runs is None else runs
    if not needs_arm(seen, self_id):
        print('successor: another tick is already queued or running, so nothing was armed')
        return True
    ok, msg = dispatch_tick(target)
    print('successor: armed a tick for %s: %s %s'
          % (target.strftime('%Y-%m-%dT%H:%M:%SZ'), ok, msg))
    return ok


def dispatch_build():
    return _gh('workflow', 'run', 'khabar-brain-auto-start.yml', '--repo', REPO, '--ref', 'main')


COLLECT_EVERY_MIN = 30
COLLECT_WF = 'khabar-brain-auto-collect.yml'


def collect_runs(limit=5):
    """The newest collector runs as gh reports them, or None when the list cannot be read."""
    ok, out = _gh_raw('run', 'list', '--repo', REPO, '--workflow', COLLECT_WF,
                      '--limit', str(limit), '--json', 'status,databaseId,createdAt')
    if not ok:
        return None
    try:
        return json.loads(out or '[]')
    except ValueError:
        return None


def collect_due(runs, now, every_min=COLLECT_EVERY_MIN):
    """Whether the clock should start a collection itself.

    main 2026-12-12 (pk: "Make it automatic so you don't have to do anything"): the collector's twenty-minute cron
    is best-effort and GitHub is currently delaying it - on 2026-12-12 it did not fire for six hours while a finished
    reel sat on Kaggle. The tick is alive and is already the chain's own clock, so it starts a collection when none is
    running and the last one is older than every_min. Two movers with the collector's own locks beats one that GitHub
    can starve; the collector's cron stays as the second path.
    """
    if runs is None:
        return False          # unreadable list: the collector's own cron is still there, do not guess
    for r in runs:
        if r.get('status') in ('queued', 'in_progress'):
            return False      # a collection is already running or waiting: never a second mover
    if not runs:
        return True
    try:
        last = datetime.datetime.fromisoformat(str(runs[0].get('createdAt')).replace('Z', '+00:00'))
    except Exception:
        return False
    return (now - last) >= datetime.timedelta(minutes=every_min)


def dispatch_collect():
    return _gh('workflow', 'run', COLLECT_WF, '--repo', REPO, '--ref', 'main')


def ensure_collect(now=None):
    """Start a collection if one is due. Returns (started, message); never raises."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    if not collect_due(collect_runs(), now):
        return False, 'a collection is running or recent, so the clock did not start one'
    ok, msg = dispatch_collect()
    return ok, msg


def _cfg():
    return json.loads(Path(CONFIG).read_text())


def _slots():
    return _cfg().get('post_slots') or []


def _holds():
    """Slots deliberately kept dark, as ISO UTC instants ("2026-12-11T14:15:00Z").

    main 2026-12-11: pk pulled the 20:00 post and wants that slot dark for tonight only, with auto-post left on for
    the days after. A dated entry here does exactly that and is undone by deleting the line."""
    out = []
    for raw in _cfg().get('hold_slots') or []:
        try:
            out.append(datetime.datetime.fromisoformat(str(raw).replace('Z', '+00:00')))
        except Exception:
            continue
    return out


def slot_held(slot, holds, window_min=1):
    return any(abs((h - slot).total_seconds()) <= window_min * 60 for h in holds)


def load_posts():
    try:
        return json.loads(Path(LEDGER).read_text()).get('posts', [])
    except Exception:
        return []


def slot_covered(until, lead_min, posts, window_min=90):
    """Whether the slot this tick is aiming at already has a post booked for it.

    Without this, a tick at slot-3 h starts a build for a slot the previous reel already filled, which spends a
    whole GPU session on a reel that then books a later slot the next tick was going to fill anyway."""
    slot = until + datetime.timedelta(minutes=lead_min)
    for p in posts or []:
        if str(p.get('status')) != 'scheduled':
            continue
        try:
            at = datetime.datetime.fromisoformat(str(p.get('scheduled_for')).replace('Z', '+00:00'))
        except Exception:
            continue
        if abs((at - slot).total_seconds()) <= window_min * 60:
            return True
    return False


def cmd_plan(until_arg):
    now = datetime.datetime.now(datetime.timezone.utc)
    until = (datetime.datetime.strptime(until_arg, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc)
             if until_arg else next_target(now, _slots()))
    p = plan(now, until)
    print('until=%s' % until.strftime('%Y-%m-%dT%H:%M:%SZ'))
    print('action=%s' % p['action'])
    print('sleep=%d' % p['sleep'])
    print('now=%s remaining_min=%d' % (now.strftime('%Y-%m-%dT%H:%M:%SZ'), p['remaining'] // 60), file=sys.stderr)


def cmd_sleep(seconds):
    target = time.time() + int(seconds)
    last = 0
    while True:
        left = int(target - time.time())
        if left <= 0:
            return
        if int(seconds) - left - last >= 900:
            last = int(seconds) - left
            print('slept %d of %d min' % (last // 60, int(seconds) // 60), flush=True)
        time.sleep(min(left, 60))


def cmd_act(action, until_arg):
    now = datetime.datetime.now(datetime.timezone.utc)
    if action == 'hop':
        # 2026-12-11 live: the hop passed the CLI string straight to dispatch_tick, which calls strftime, so
        # every hop died with AttributeError and the always() net re-armed the same target instead. Same
        # outcome, one red run, and the hop had never run before tonight to show it.
        target = (datetime.datetime.strptime(until_arg, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc)
                  if isinstance(until_arg, str) else until_arg)
        ok, msg = dispatch_tick(target)
        print('hop: dispatched the same target %s: %s %s'
              % (target.strftime('%Y-%m-%dT%H:%M:%SZ'), ok, msg))
        return 0 if ok else 1
    until = (datetime.datetime.strptime(until_arg, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc)
             if until_arg else now)
    # collect before building: a finished Kaggle session is a reel nobody has posted yet, and the collector's cron
    # cannot be relied on. Guarded inside ensure_collect (auto off, a collection already live, one per 30 min).
    c_ok, c_msg = ensure_collect(now)
    print('collect: %s %s' % ('started' if c_ok else 'not started', c_msg))
    # arm the next slot BEFORE the build, so a failed build cannot stop the clock. This is the only place the
    # clock is armed: arming on start made every tick the newest run and spawned 21 ticks in five minutes.
    armed = ensure_successor(until, self_id=os.environ.get('GITHUB_RUN_ID'))
    slot_at = until + datetime.timedelta(minutes=LEAD_MIN)
    if slot_held(slot_at, _holds()):
        print('the slot at %s is held dark by auto_post.json hold_slots, so no build is started'
              % slot_at.strftime('%Y-%m-%dT%H:%M:%SZ'))
        return 0 if armed else 1
    if slot_covered(until, LEAD_MIN, load_posts()):
        print('the slot at %s already has a post booked, so no build is started'
              % (until + datetime.timedelta(minutes=LEAD_MIN)).strftime('%Y-%m-%dT%H:%M:%SZ'))
        # the clock must still say so loudly when the arm failed, or the chain dies on a green run
        return 0 if armed else 1
    built, bmsg = dispatch_build()
    print('started the guarded build (auto-start): %s %s' % (built, bmsg))
    if not built or not armed:
        return 1
    return 0


def cmd_arm_next(until_arg):
    """Failure net: a tick that died before acting still leaves a tick behind for the same target."""
    now = datetime.datetime.now(datetime.timezone.utc)
    until = (datetime.datetime.strptime(until_arg, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc)
             if until_arg else now)
    target = until if until > now else next_target(now, _slots())
    self_id = os.environ.get('GITHUB_RUN_ID')
    if not needs_arm(tick_runs(), self_id):
        print('failure net: a tick newer than this one is already queued or running, so the clock is held and '
              'nothing was dispatched')
        return 0
    ok, msg = dispatch_tick(target)
    print('failure net: dispatched a tick for %s: %s %s' % (target.strftime('%Y-%m-%dT%H:%M:%SZ'), ok, msg))
    return 0 if ok else 1


if __name__ == '__main__':
    argv = sys.argv[1:]
    cmd = argv[0] if argv else ''
    def arg(name, default=''):
        return argv[argv.index('--' + name) + 1] if ('--' + name) in argv else default
    if cmd == 'arm-successor':
        # main 2026-12-12: "the tick restarting itself is the more reliable shape, with the watchdog as the second
        # path". Arming at the END of a tick only helps a tick that reaches its end; a tick cancelled by the six-hour
        # job limit dies mid-sleep and leaves nothing behind, which is how tonight's clock nearly stopped. Arming at
        # the start means the successor is already queued before this tick does anything. needs_arm refuses whenever
        # another tick is queued or running, so this cannot spawn a second clock.
        until_s = arg('until')
        until = (datetime.datetime.strptime(until_s, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc)
                 if until_s else datetime.datetime.now(datetime.timezone.utc))
        ok, msg = ensure_successor(until, self_id=os.environ.get('GITHUB_RUN_ID'))
        print('successor: %s %s' % ('armed' if ok else 'refused', msg))
        raise SystemExit(0 if ok else 0)
    elif cmd == 'collect':
        ok, msg = ensure_collect()
        print('collect: %s %s' % ('started' if ok else 'not started', msg))
        raise SystemExit(0 if ok else 0)
    elif cmd == 'plan':
        cmd_plan(arg('until'))
    elif cmd == 'sleep':
        cmd_sleep(arg('seconds', '0'))
    elif cmd == 'act':
        raise SystemExit(cmd_act(arg('action', 'build'), arg('until')))
    elif cmd == 'arm-next':
        raise SystemExit(cmd_arm_next(arg('until')))
    else:
        print('usage: chain_tick.py plan|sleep|act|arm-next|arm-successor|collect [--until ISO] [--seconds N] '
              '[--action build|hop]')
        raise SystemExit(2)
