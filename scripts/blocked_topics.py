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
import json
from pathlib import Path

COOLDOWN_DAYS = 14
KEY = 'gate_blocked_topics'
SINCE = 'gate_blocked_since'
# main 2026-12-11: a fact that comes back on today's verification is on probation. The 2-in-2-runs rule is not
# touched: everything else still needs two failures. A probation fact needs one, because it was blocked for a
# defect that verification says is gone, and if the gate disagrees we want it off the board immediately.
UNBLOCKED = 'gate_unblocked'
RECORD = 'gate_blocked_record'
HISTORY = Path(__file__).resolve().parent.parent / 'assets' / 'facts' / 'used_history.json'


def active_blocked(history, today=None):
    """The blocked-topic slugs still inside their cooldown. history is the parsed
    used_history.json; the since-map is seeded in place for the next commit."""
    today = today or datetime.datetime.utcnow().date()
    topics = list(history.get(KEY, []))
    since = history.setdefault(SINCE, {})
    for t in topics:
        if t not in since:
            since[t] = today.strftime('%Y-%m-%d')  # legacy entries start their cooldown today
    unblocked = history.get(UNBLOCKED) or {}
    out = []
    for t in topics:
        if t in unblocked:
            continue
        try:
            d = datetime.date.fromisoformat(since.get(t, ''))
        except ValueError:
            d = today
        if (today - d).days < COOLDOWN_DAYS:
            out.append(t)
    return out


def unblock_with_verification(history, ids, verification, today=None):
    """Bring facts back with the verification record attached, and put them on probation.

    Only a fact that verify_facts.py approved today is unblocked. The record is written into the ledger entry so
    the reason it came back is on the record rather than in a commit message.
    """
    today = today or datetime.datetime.utcnow().date()
    stamp = today.strftime('%Y-%m-%d')
    key = history.setdefault(KEY, [])
    since = history.setdefault(SINCE, {})
    record = history.setdefault(RECORD, {})
    unblocked = history.setdefault(UNBLOCKED, {})
    done = []
    for fid in ids:
        v = verification.get(fid) or {}
        if not v.get('approved'):
            continue
        if fid in key:
            key.remove(fid)
        since.pop(fid, None)
        unblocked[fid] = {'unblocked_at': stamp, 'probation': True,
                          'verified_at': v.get('checked_at'), 'pages': v.get('pages') or {}}
        record[fid] = {'status': 'unblocked', 'at': stamp,
                       'reason': 'verify_facts approved today; on probation, one gate failure re-blocks'}
        done.append(fid)
    return done


def keep_blocked(history, failures, today=None):
    """Leave a fact blocked and put today's specific reason on the record."""
    today = today or datetime.datetime.utcnow().date()
    stamp = today.strftime('%Y-%m-%d')
    since = history.setdefault(SINCE, {})
    record = history.setdefault(RECORD, {})
    for fid, reason in failures.items():
        since[fid] = stamp
        record[fid] = {'status': 'blocked', 'at': stamp, 'reason': str(reason)[:400]}
    return sorted(failures)


def reblock_on_failure(topic, signature, history_path=None):
    """A probation fact that fails a gate goes straight back on the block. Other topics are untouched."""
    path = Path(history_path or HISTORY)
    try:
        history = json.loads(path.read_text())
    except Exception:
        return False
    unblocked = history.get(UNBLOCKED) or {}
    if topic not in unblocked:
        return False
    today = datetime.datetime.utcnow().date().strftime('%Y-%m-%d')
    key = history.setdefault(KEY, [])
    if topic not in key:
        key.append(topic)
    history.setdefault(SINCE, {})[topic] = today
    history.setdefault(RECORD, {})[topic] = {'status': 're-blocked', 'at': today,
                                             'reason': 'failed a gate on probation: ' + str(signature)[:200]}
    unblocked.pop(topic, None)
    path.write_text(json.dumps(history, indent=2, ensure_ascii=False) + '\n')
    return True
