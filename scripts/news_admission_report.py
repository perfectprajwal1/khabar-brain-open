#!/usr/bin/env python3
"""Per-candidate admission report for today's Nepali news, using the production checks (prepared 2026-12-13).

Why this exists: the overnight builds kept dying before they could produce a video because the reserve they draw
from is English evergreen trivia. Refilling that reserve needs stories that actually pass admission, so this runs
the production path's own judge (news_story.attempt: fetch both bodies, build the ledger on the lane in force,
validate_ledger, topic_supply.can_support) once per candidate and prints the verdict each one gets.

It is a report, not a pool: it writes nothing to a production path, it changes no rule, and nothing reads its
output. The lane is whatever KB_EVIDENCE_LANE says, exactly as the chain reads it, so with no override this
reports what the chain would do today. Setting that variable changes the measurement, never the production config.

Usage:
    python scripts/news_admission_report.py [--out /tmp/news_admission.json] [--limit N]
"""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'validator'))

import news_feed as nf  # noqa: E402
import news_story as ns  # noqa: E402
from fact_rules import evidence_lane  # noqa: E402


def verdict_kind(verdict):
    """One short label per verdict so a sweep can be tallied without reading every line."""
    if verdict.startswith('ok:'):
        return 'pass'
    for tag in ('near-identical', 'no 5-word span', 'Need 2-8', 'bodies:', 'ledger:'):
        if tag in verdict:
            return tag
    return verdict[:40]


def main():
    argv = sys.argv[1:]
    out = Path(argv[argv.index('--out') + 1]) if '--out' in argv else Path('/tmp/news_admission.json')
    limit = int(argv[argv.index('--limit') + 1]) if '--limit' in argv else 0
    items, report = nf.poll()
    print('feeds: ' + ', '.join('%s %s(%d)' % (r['publisher'], r['status'], r['count']) for r in report), flush=True)
    print('lane: ' + evidence_lane(), flush=True)
    rows = []
    for story in nf.candidates(items)[:limit or None]:
        entry, verdict = ns.attempt(story)
        rows.append({'publisher': story['publisher'], 'title': story['title'],
                     'second': (story.get('second') or {}).get('publisher'),
                     'verdict': verdict, 'kind': verdict_kind(verdict),
                     'claims': len(entry['claims']) if entry else 0})
        print('%-12s %-46s -> %s' % (story['publisher'], story['title'][:46], verdict[:110]), flush=True)
    tally = Counter(r['kind'] for r in rows)
    payload = {'lane': evidence_lane(), 'candidates': len(rows), 'tally': dict(tally), 'rows': rows}
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1))
    print('\n%d candidates, %d passed: %s' % (len(rows), tally.get('pass', 0), dict(tally)), flush=True)
    print('wrote %s' % out, flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
