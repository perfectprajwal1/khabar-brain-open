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
