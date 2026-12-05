"""Cooldown for facts whose evidence source fetch keeps raising (GLM whole-repo audit 2026-12-05, fix 8).

A fact whose source fetch raises (403/500/timeout/DNS) otherwise burns one failed evidence
check every run forever (venus-metal-snow class). After FAILURES consecutive fetch failures
the fact is excluded from ranking for COOLDOWN_DAYS, then retried fresh. No check is loosened:
when the fact is tried again it faces the same evidence gate, and a human-forced run
(KB_ONLY_FACT) bypasses this ranking exclusion. Entries live in used_history.json under
'source_blocked_since' and are never deleted: a recovered fact keeps its failure count history.
Same shape as blocked_topics.py (gate-blocked topics).
"""
import datetime

COOLDOWN_DAYS = 14
FAILURES = 2
KEY = 'source_blocked_since'


def record_fetch_failure(history, fid, today=None):
    """Count one consecutive source-fetch failure for fid, timestamped today."""
    today = today or datetime.datetime.utcnow().date()
    m = history.setdefault(KEY, {})
    e = m.setdefault(fid, {'failures': 0})
    e['failures'] = int(e.get('failures', 0)) + 1
    e['since'] = today.strftime('%Y-%m-%d')


def clear(history, fid, today=None):
    """Reset the consecutive-failure count once the source answers again (entry kept)."""
    m = history.get(KEY) or {}
    if fid in m:
        m[fid]['failures'] = 0
        m[fid]['cleared'] = (today or datetime.datetime.utcnow().date()).strftime('%Y-%m-%d')


def active_excluded(history, today=None):
    """Fact ids whose source keeps failing and are still inside their cooldown."""
    today = today or datetime.datetime.utcnow().date()
    out = []
    for fid, e in (history.get(KEY) or {}).items():
        if int(e.get('failures', 0)) < FAILURES:
            continue
        try:
            d = datetime.date.fromisoformat(e.get('since', ''))
        except ValueError:
            continue
        if (today - d).days < COOLDOWN_DAYS:
            out.append(fid)
    return out
