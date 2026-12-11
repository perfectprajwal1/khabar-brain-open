"""failure-log.json + grow queue (pk 2026-11-26: every failure becomes a new check).

Every failed story attempt appends one record with a SIGNATURE:
stage:check_id:reason with numbers, hex and run-specific ids stripped. The
durable grow queue (assets/facts/grow-queue.json) counts records by signature;
a signature seen 2+ times becomes a candidate for the grow job, which turns it
into a permanent check or template via the PR flow. Never auto-merged to main.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / 'assets/facts/grow-queue.json'

_NUM = re.compile(r'\d+')
_HEX = re.compile(r'\b[0-9a-f]{8,}\b')


def signature(stage, check_id, reason):
    r = _NUM.sub('N', _HEX.sub('H', str(reason).lower()))
    r = re.sub(r'\s+', ' ', r).strip()[:120]
    return '%s:%s:%s' % (stage, check_id, r)


def record(out_dir, story_id, stage, check_id, reason, repair=None, outcome='story_skipped'):
    """Append one failure record to the run-local failure-log.json."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    log_path = out / 'failure-log.json'
    log = json.loads(log_path.read_text()) if log_path.exists() else []
    entry = {
        'story_id': story_id, 'stage': stage, 'check_id': check_id,
        'reason': str(reason)[:400], 'signature': signature(stage, check_id, reason),
        'repair': repair, 'outcome': outcome,
        'at': datetime.now(timezone.utc).isoformat(),
    }
    log.append(entry)
    log_path.write_text(json.dumps(log, indent=2))
    # 2026-12-11: a fact that came back on verification is on probation, and one gate failure re-blocks it. This
    # runs on every failure path because every failure comes through here, so it cannot be forgotten at a site.
    try:
        import blocked_topics
        blocked_topics.reblock_on_failure(story_id, entry['signature'])
    except Exception:
        pass
    return entry


def merge_queue(run_log_path, queue_path=QUEUE):
    """Fold a run's failure-log into the durable grow queue, keyed by signature."""
    run_log = json.loads(Path(run_log_path).read_text())
    queue = json.loads(queue_path.read_text()) if queue_path.exists() else {}
    merged = queue.setdefault('_merged_logs', [])
    key = str(run_log_path)
    if key in merged:
        return queue  # idempotent: one run's log folds in exactly once
    merged.append(key)
    for entry in run_log:
        sig = entry['signature']
        q = queue.setdefault(sig, {'signature': sig, 'count': 0, 'first_seen': entry['at'],
                                   'status': 'open', 'attempts': 0, 'examples': []})
        q['count'] += 1
        q['last_seen'] = entry['at']
        if len(q['examples']) < 3:
            q['examples'].append({'story_id': entry['story_id'], 'reason': entry['reason']})
        if q['count'] >= 3 and q.get('status') == 'merged':
            q['status'] = 'open'  # came back after a merged fix: reopen
    queue_path.write_text(json.dumps(queue, indent=2))
    return queue


def grow_candidates(queue_path=QUEUE):
    """Signatures worth a grow PR: repeated, still open, not over-attempted."""
    queue = json.loads(queue_path.read_text()) if queue_path.exists() else {}
    return [q for q in queue.values() if isinstance(q, dict)
            and q.get('status') == 'open' and q.get('count', 0) >= 2 and q.get('attempts', 0) < 3]
