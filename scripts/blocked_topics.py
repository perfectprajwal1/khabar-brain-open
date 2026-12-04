"""Cooldown for gate-blocked topics (pk 2026-12-04 GLM audit, fix relayed by main).

Before: gate_blocked_topics in used_history.json excluded a topic FOREVER (the pool only
shrank; 20 topics and growing). Now a blocked topic is excluded for COOLDOWN_DAYS, then
discovery may propose it fresh - the same gates judge it again, so this un-shrinks the
pool without loosening any check. Entries are never deleted: legacy entries carry no
timestamp and start their cooldown on the day this first runs; the since-map is written
back into used_history.json by the normal ledger commit. A topic re-blocked after its
cooldown simply gets excluded again (the exclusion list itself is unchanged).
"""
import datetime

COOLDOWN_DAYS = 14
KEY = 'gate_blocked_topics'
SINCE = 'gate_blocked_since'


def active_blocked(history, today=None):
    """The blocked-topic slugs still inside their cooldown. history is the parsed
    used_history.json; the since-map is seeded in place for the next commit."""
    today = today or datetime.datetime.utcnow().date()
    topics = list(history.get(KEY, []))
    since = history.setdefault(SINCE, {})
    for t in topics:
        if t not in since:
            since[t] = today.strftime('%Y-%m-%d')  # legacy entries start their cooldown today
    out = []
    for t in topics:
        try:
            d = datetime.date.fromisoformat(since.get(t, ''))
        except ValueError:
            d = today
        if (today - d).days < COOLDOWN_DAYS:
            out.append(t)
    return out
