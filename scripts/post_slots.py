"""Fixed posting slots for the auto chain (pk 2026-12-03 12:39 PM: morning 7-8, day 4 PM, night 8 PM).

next_slot(now_utc, slots) -> the next slot strictly after now (+2 min so Buffer never gets a
past dueAt), as an aware UTC datetime. Slots are "HH:MM" Nepal time (no DST, always +05:45).
No slot config -> None, and the caller keeps the old shareNow behavior.
"""
import datetime

TZ = datetime.timezone(datetime.timedelta(hours=5, minutes=45))
GRACE = datetime.timedelta(minutes=2)


def parse(slots):
    out = []
    for s in slots or []:
        try:
            h, m = str(s).split(':')
            h, m = int(h), int(m)
            if 0 <= h <= 23 and 0 <= m <= 59:
                out.append((h, m))
        except (ValueError, TypeError):
            continue
    return sorted(out)


def next_slot(now, slots):
    times = parse(slots)
    if not times:
        return None
    local = now.astimezone(TZ) + GRACE
    for day_offset in (0, 1):
        day = (local + datetime.timedelta(days=day_offset)).date()
        for h, m in times:
            cand = datetime.datetime(day.year, day.month, day.day, h, m, tzinfo=TZ)
            if cand > local:
                return cand.astimezone(datetime.timezone.utc)
    raise AssertionError('unreachable: tomorrow always has a slot')


def iso(dt):
    return dt.strftime('%Y-%m-%dT%H:%M:%S.000Z')


class SlotError(Exception):
    pass


def booked(ledger):
    """Slot ISO strings already taken by a live booking (accepted/scheduled/attempting)."""
    out = set()
    for p in (ledger or {}).get('posts', []):
        if p.get('status') == 'refused':
            continue
        if p.get('scheduled_for'):
            out.add(p['scheduled_for'])
    return out


def next_free_slot(now, slots, ledger):
    """The next slot after now that no ledger booking already holds."""
    cand = next_slot(now, slots)
    if cand is None:
        return None
    taken = booked(ledger)
    while iso(cand) in taken:
        cand = next_slot(cand + GRACE, slots)
    return cand


def immediate(cfg):
    """True when the channel posts the moment a reel clears its checks.

    pk 2026-12-12 via main: "No time limit anytime can post" and "Remove time limit from buffer". There are no fixed
    slots any more; the only limits are a failed check and the daily cap. The config switch is post_mode: immediate,
    so the old slot behaviour is still available by removing it.
    """
    return str((cfg or {}).get('post_mode') or '').strip().lower() == 'immediate'


def resolve_due(cfg, ledger, now):
    """The due datetime for a new post, or None for "publish now", or SlotError.

    In immediate mode the answer is None: buffer_post sends shareNow, so the reel is not added to any queue and Buffer's
    own posting schedule never holds it. Otherwise the approved slots decide, and a missing or invalid slot list still
    fails closed rather than falling back to shareNow."""
    if immediate(cfg):
        return None
    slots = (cfg or {}).get('post_slots')
    if not parse(slots):
        raise SlotError('post_slots missing or invalid in auto_post.json; refusing to post outside the approved slots')
    return next_free_slot(now, slots, ledger)
