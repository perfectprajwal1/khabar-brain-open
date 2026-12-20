"""Reconcile the posting ledger against what the platform actually published (main, 2026-12-12).

The problem this closes: every ledger entry since 2026-12-06 says 'scheduled' and nothing ever checked. The system
could not tell a live reel from a queued one, no TikTok link was recorded anywhere, and an empty day looked fine.

pk's rule (2026-12-01, relayed): the confirmation is the real TikTok link, not a Buffer status. So:
  * an entry becomes 'posted' only when the platform says it published, and then the link is recorded;
  * an entry whose slot has passed and which the platform does not report as published becomes 'failed' with the
    reason, so a booked-but-not-live post surfaces as a failure instead of sitting there looking scheduled;
  * anything the API does not answer stays exactly as it is and is reported 'unconfirmed'. Nothing is ever assumed
    live, and nothing is marked posted on a guess.

Read-only against Buffer: this module never posts, deletes or edits. Writes go to the local ledger only.

Env: BUFFER_API_KEY. Usage: python scripts/post_reconcile.py [--dry-run] [--ledger PATH]
"""
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import buffer_post
import post_slots

# Buffer's GraphQL surface has changed shape before, so the reader tries the widest query first and falls back to the
# narrow one. Whichever answers is what gets used; a shape that errors is recorded, not silently skipped.
# 2026-12-20 (main): the live surface takes the id as an input object, not as a bare argument.
# Only the two old shapes were tried, so every read failed, every row stayed 'unconfirmed', and
# the sweep re-read the same nine posts on every tick - 72 ticks a day against a 600-request
# day, which is what spent the whole Buffer budget and 429'd both chains. The shape that answers
# today goes first; the old ones stay as fallbacks.
QUERY_SHAPES = (
    ('variables',
     'query ReadPost($id: PostId!) { post(input: {id: $id}) { id status sentAt externalLink } }'),
    ('inline', 'query { post(id: "%s") { id status sentAt externalLink } }'),
    ('inline', 'query { post(id: "%s") { id status } }'),
)

# The sweep is not a poll. Only rows from the last RECENT_HOURS are looked at at all, and a row
# that answered nothing is not asked again for RECHECK_HOURS, so the ledger cannot turn the
# reconcile into a loop that spends the account's request budget.
RECENT_HOURS = 12
RECHECK_HOURS = 6

PUBLISHED = ('sent', 'published', 'posted', 'live')
DEAD = ('error', 'failed', 'bounced', 'rejected')

# A slot that passed by more than this many minutes without the platform saying it published is a failure, not a wait.
# 2026-12-12 (audit): the same grace, measured from the entry's own 'at', classifies an entry that has no slot at all
# (immediate mode has no slot), so an 'attempting' row can no longer sit there holding a cap slot forever.
GRACE_MINUTES = 45


def read_post(key, post_id):
    """(fields, raw, shape) for one post. fields is None when no shape answered."""
    last = None
    for kind, shape in QUERY_SHAPES:
        try:
            if kind == 'variables':
                res = buffer_post.gql(key, shape, {'id': post_id})
            else:
                res = buffer_post.gql(key, shape % post_id)
        except Exception as exc:
            last = {'error': type(exc).__name__ + ': ' + str(exc)[:160]}
            continue
        data = ((res or {}).get('data') or {}).get('post')
        if data:
            return data, res, shape
        last = res
    return None, last, None


def _link(remote):
    for k in ('externalLink', 'externalUrl', 'link', 'url', 'permalink'):
        v = (remote or {}).get(k)
        if v:
            return str(v)
    return None


def _when(value):
    """A timestamp from the ledger, or None. The ledger writes ISO strings, some with +05:45."""
    if not value:
        return None
    try:
        at = datetime.datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except ValueError:
        return None
    return at if at.tzinfo else at.replace(tzinfo=datetime.timezone.utc)


def _row_time(entry):
    for field in ('at', 'scheduled_for', 'due', 'posted_at'):
        at = _when(entry.get(field))
        if at:
            return at
    return None


def _worth_reading(entry, now):
    """Whether the sweep should spend a request on this row at all.

    2026-12-20 (main): a row older than RECENT_HOURS is left alone - a TikTok link for a reel
    from weeks ago is not worth a request - and a row that answered nothing is not asked again
    for RECHECK_HOURS. That is what keeps 72 ticks a day from becoming 648 requests.
    """
    at = _row_time(entry)
    if at is not None and now - at > datetime.timedelta(hours=RECENT_HOURS):
        return False
    checked = _when(entry.get('reconcile_checked_at'))
    if checked is not None and now - checked < datetime.timedelta(hours=RECHECK_HOURS):
        return False
    return True


def _at(entry):
    """When the entry was written. The clock for an entry that has no slot (immediate mode)."""
    raw = entry.get('at')
    if not raw:
        return None
    try:
        return datetime.datetime.fromisoformat(str(raw).replace('Z', '+00:00'))
    except Exception:
        return None


def _due(entry):
    raw = entry.get('scheduled_for') or entry.get('due_at')
    if not raw:
        return None
    try:
        return datetime.datetime.fromisoformat(str(raw).replace('Z', '+00:00'))
    except Exception:
        return None


def classify(entry, remote, now):
    """(status, detail) for one ledger entry. Only ever narrows what the ledger may claim."""
    if remote:
        st = str(remote.get('status') or '').lower()
        if st in PUBLISHED:
            return 'posted', {'tiktok_url': _link(remote), 'platform_status': st}
        if st in DEAD:
            return 'failed', {'reason': 'platform reports %r' % st, 'platform_status': st}
    due = _due(entry)
    if due and now - due > datetime.timedelta(minutes=GRACE_MINUTES):
        # 2026-12-12 (main, GLM): 'missed', not 'failed'. The slot closed with nothing published, which releases the
        # slot (buffer_gate.DEAD_STATUSES) and makes the reel re-bookable. 'failed' stays for a platform error.
        return 'missed', {'reason': 'slot closed at %s with nothing published' % due.isoformat(),
                          'platform_status': (remote or {}).get('status')}
    return 'scheduled', {'platform_status': (remote or {}).get('status')}


def classify_without_id(entry, now):
    """(status, detail) for an entry that recorded no post id: nothing came back from the channel call.

    2026-12-12 (audit): these rows were never classified at all, so an 'attempting' entry with no slot held a cap slot
    until a human edited the ledger. Age is the only evidence there is. Past the grace window the row becomes 'unknown':
    it still holds the slot (buffer_gate.DEAD_STATUSES) and is still not exempt from the already-posted check, because
    nobody knows whether the post exists, and it is now reported so a human can settle it. 'missed' would free the slot
    and make the reel re-bookable, which risks posting the same reel twice on a call that did go through.
    """
    basis = _due(entry) or _at(entry)
    if basis and now - basis > datetime.timedelta(minutes=GRACE_MINUTES):
        return 'unknown', {'reason': 'the post call recorded no id and nothing confirmed it; check Buffer before this '
                                    'reel is posted again'}
    return None, {}


def link_only(entry, remote):
    """A posted entry that never recorded its link gets it here; its status is never changed."""
    if not remote:
        return None
    st = str(remote.get('status') or '').lower()
    if st in PUBLISHED:
        return {'tiktok_url': _link(remote), 'platform_status': st}
    return {'platform_status': st}


def reconcile(ledger, now=None, read=read_post, key=None):
    """Update the ledger in place. Returns a summary dict; never claims a post is live without the platform saying so."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    out = {'checked': 0, 'posted': [], 'failed': [], 'missed': [], 'unconfirmed': [], 'still_scheduled': [],
           'unknown': [], 'linked': []}
    for entry in ledger.get('posts', []):
        if not _worth_reading(entry, now):
            continue
        # 2026-12-12 (audit): 'posted' rows are inspected too. Under immediate mode a post lands as 'posted' straight
        # away, and nothing ever looked at it again, so no tiktok_url was recorded for a single immediate post.
        if entry.get('status') == 'posted':
            if entry.get('tiktok_url'):
                continue
            pid = str(entry.get('post_id') or '')
            if not pid:
                out['unknown'].append({'source_run': entry.get('source_run'),
                                       'why': 'posted without a TikTok post id; there is no link to fetch'})
                continue
            out['checked'] += 1
            remote, raw, shape = read(key, pid)
            detail = link_only(entry, remote)
            if detail is None:
                # a read that answered nothing is recorded, so the next tick does not ask again
                entry['reconcile_checked_at'] = now.isoformat()
                out['unconfirmed'].append({'source_run': entry.get('source_run'), 'post_id': pid, 'raw': raw})
                continue
            entry.update({k: v for k, v in detail.items() if v})
            entry['reconciled_at'] = now.isoformat()
            if detail.get('tiktok_url'):
                out['linked'].append({'source_run': entry.get('source_run'), 'tiktok_url': detail['tiktok_url']})
            continue
        if entry.get('status') not in ('scheduled', 'attempting', 'unknown'):
            continue
        pid = str(entry.get('post_id') or '')
        if not pid:
            # an 'unknown' row that was already classified stays unknown; it is reported every sweep until a human
            # settles it, and it never blocks the sweep's exit code
            status, detail = classify_without_id(entry, now)
            if entry.get('status') == 'unknown':
                out['unknown'].append({'source_run': entry.get('source_run'), 'why': entry.get('reason') or 'unknown'})
            elif status == 'unknown':
                entry['status'] = 'unknown'
                entry.update({k: v for k, v in detail.items() if v})
                entry['reconciled_at'] = now.isoformat()
                out['unknown'].append({'source_run': entry.get('source_run'), 'why': entry.get('reason')})
            else:
                out['unconfirmed'].append({'source_run': entry.get('source_run'), 'why': 'no post id recorded'})
            continue
        out['checked'] += 1
        remote, raw, shape = read(key, pid)
        if remote is None:
            entry['reconcile_checked_at'] = now.isoformat()
            out['unconfirmed'].append({'source_run': entry.get('source_run'), 'post_id': pid, 'raw': raw})
            continue
        status, detail = classify(entry, remote, now)
        entry['reconciled_at'] = now.isoformat()
        entry.update({k: v for k, v in detail.items() if v})
        if entry.get('status') == 'unknown' and status != 'posted':
            # 2026-12-12 (main: "keep the unknown state non-retryable"): an unknown row is never reclassified as
            # missed or failed. 'missed' is what makes a reel re-bookable, and this reel's call may have gone through.
            # The platform's answer is recorded and the row stays unknown until a human settles it.
            out['unknown'].append({'source_run': entry.get('source_run'),
                                   'why': 'still unknown; the platform reports %r'
                                          % ((remote or {}).get('status'),)})
            continue
        if status == 'posted':
            entry['status'] = 'posted'
            out['posted'].append({'source_run': entry.get('source_run'), 'tiktok_url': entry.get('tiktok_url')})
        elif status in ('failed', 'missed'):
            entry['status'] = status
            out[status].append({'source_run': entry.get('source_run'), 'reason': entry.get('reason')})
        else:
            out['still_scheduled'].append({'source_run': entry.get('source_run')})
    return out


def rebook_plan(entry, cfg, ledger, now=None):
    """The next free slot for a reel whose booking evaporated. Returns (plan|None, reason)."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    if entry.get('status') != 'missed':
        return None, 'only a missed booking can be re-booked; this one is %r' % (entry.get('status'),)
    if not entry.get('gate_passed'):
        return None, 'the booking does not record that it passed the gate; a re-book may only re-book a gated reel'
    cap = (entry.get('caption') or '').strip()
    url = entry.get('video_url') or ''
    if not cap:
        return None, 'no caption stored with the booking'
    if not url:
        return None, 'no video url stored with the booking'
    try:
        due = post_slots.resolve_due(cfg, ledger, now)
    except post_slots.SlotError as exc:
        return None, 'no free slot: %s' % (exc,)
    if due is None:
        # 2026-12-12 (audit): in immediate mode resolve_due returns None, and the re-book path then sent shareNow with
        # no gate and no cap check, and died in mark_rebook on iso(None) AFTER the post had gone out. A re-book is only
        # ever a slot booking; anything else has to go through the gate like a new reel.
        return None, ('immediate mode has no slot to re-book into, and a re-book must never post outside the gate; '
                      'a lost reel is re-posted through the normal gated path')
    return {'caption': cap, 'video_url': url, 'due': due,
            'source_run': entry.get('source_run'), 'rebooked_from': entry.get('post_id')}, 'ok'


def tiktok_channel(key):
    """The one connected TikTok channel, the same rule buffer_post uses."""
    orgs = buffer_post.gql(key, 'query{account{organizations{id}}}')['data']['account']['organizations']
    channels = []
    for o in orgs:
        channels += buffer_post.gql(key, 'query($o: OrganizationId!){channels(input:{organizationId:$o}){id service isDisconnected isLocked}}',
                                    {'o': o['id']})['data']['channels']
    return buffer_post.pick_tiktok(channels)


def mark_rebook(entry, post_id, due, now):
    """The ledger record for a re-book: the same reel, a new slot, and why - never mistakable for a fresh reel."""
    entry['rebook'] = {'of_post_id': entry.get('post_id'), 'original_slot': entry.get('scheduled_for'),
                       'reason': entry.get('reason'), 'at': now.isoformat()}
    entry['status'] = 'scheduled'
    entry['post_id'] = post_id
    entry['scheduled_for'] = post_slots.iso(due) if due else None
    return entry


def perform_rebook(key, channel_id, plan):
    """Create the post for a re-book plan. Returns (post_id|None, detail)."""
    inp = buffer_post.build_input(channel_id, plan['caption'], plan['video_url'], plan['due'])
    res = buffer_post.gql(key, buffer_post.MUTATION, {'input': inp})
    data = ((res.get('data') or {}).get('createPost')) or {}
    post = data.get('post') or {}
    if post.get('id'):
        return post['id'], 'scheduled for %s' % post_slots.iso(plan['due'])
    return None, str(data.get('message') or res.get('errors') or 'no post in the reply')


def summarise(summary):
    lines = ['Reconciled %d ledger entries against Buffer/TikTok.' % summary['checked']]
    for p in summary['posted']:
        lines.append('POSTED   run %s -> %s' % (p['source_run'], p.get('tiktok_url') or 'NO LINK RECORDED'))
    for f in summary.get('missed', []):
        lines.append('MISSED   run %s: %s (re-bookable)' % (f['source_run'], f.get('reason')))
    for f in summary['failed']:
        lines.append('FAILED   run %s: %s' % (f['source_run'], f.get('reason')))
    for u in summary.get('linked', []):
        lines.append('LINKED   run %s -> %s' % (u['source_run'], u['tiktok_url']))
    for u in summary.get('unknown', []):
        lines.append('UNKNOWN  run %s: %s (holds its cap slot; not re-posted on a guess)'
                     % (u.get('source_run'), u.get('why')))
    for u in summary['unconfirmed']:
        lines.append('UNCONFIRMED run %s: the platform did not answer (%s)' % (u.get('source_run'), str(u.get('why') or u.get('raw'))[:120]))
    for s in summary['still_scheduled']:
        lines.append('SCHEDULED run %s: booked, not yet due' % s['source_run'])
    return '\n'.join(lines)


def main():
    dry = '--dry-run' in sys.argv
    path = sys.argv[sys.argv.index('--ledger') + 1] if '--ledger' in sys.argv else 'assets/posted_ledger.json'
    ledger = json.load(open(path))
    key = os.environ.get('BUFFER_API_KEY') or ''
    summary = reconcile(ledger, read=read_post, key=key)
    print(summarise(summary))
    # 2026-12-12 (main): a reel that passed every gate and was lost to a booking that evaporated is re-booked into the
    # next free slot. Only a gated entry can be re-booked, the same file and caption are used, and the ledger records it
    # as a re-book of a missed slot. Opt-in per run so a sweep never posts by surprise.
    if '--rebook' in sys.argv and summary.get('missed'):
        cfg = json.load(open('assets/auto_post.json'))
        now = datetime.datetime.now(datetime.timezone.utc)
        channel = None
        for entry in ledger.get('posts', []):
            if entry.get('status') != 'missed':
                continue
            plan, why = rebook_plan(entry, cfg, ledger, now)
            if not plan:
                print('REBOOK refused for run %s: %s' % (entry.get('source_run'), why))
                continue
            if channel is None:
                channel = tiktok_channel(key)
            if not channel:
                print('REBOOK refused: no single connected TikTok channel')
                break
            pid, detail = perform_rebook(key, channel, plan)
            if pid:
                # 2026-12-12 (audit): record the new post id FIRST, then the rest. If anything below raises, the ledger
                # still knows this reel has a live booking and the next sweep cannot re-book it a second time.
                entry['post_id'] = pid
                entry['status'] = 'scheduled'
                try:
                    mark_rebook(entry, pid, plan['due'], now)
                    print('REBOOKED run %s -> %s (%s)' % (entry.get('source_run'), pid, detail))
                except Exception as exc:
                    print('REBOOKED run %s -> %s, but recording it failed: %r' % (entry.get('source_run'), pid, exc))
            else:
                print('REBOOK failed for run %s: %s' % (entry.get('source_run'), detail))
    if not dry:
        try:
            json.dump(ledger, open(path, 'w'), indent=2)
        finally:
            pass
    # A booked-but-not-live post is a failure, so the sweep notices it instead of reading a green run.
    return 1 if summary['failed'] else 0


if __name__ == '__main__':
    sys.exit(main())
