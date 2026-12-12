"""Mark every pre-cutoff ledger entry 'unreconcilable', once (main, 2026-12-12).

The ledger has entries going back to 2026-12-06 that were booked but never confirmed, and they cannot be confirmed now:
Buffer will not retroactively confirm a slot that old. Marking them unreconcilable keeps the record, stops them turning
the reconciliation sweep permanently red, and leaves only posts from the cutoff onward able to fail.

Nothing is deleted: the prior status is kept in `prior_status` and the reason in `unreconcilable_reason`.

Usage: python scripts/ledger_unreconcilable.py --cutoff 2026-12-12 [--dry-run]
"""
import json
import sys
from collections import Counter

PATH = 'assets/posted_ledger.json'


def main():
    cutoff = sys.argv[sys.argv.index('--cutoff') + 1] if '--cutoff' in sys.argv else '2026-12-12'
    dry = '--dry-run' in sys.argv
    led = json.load(open(PATH))
    posts = led.get('posts', [])
    marked, skipped = [], []
    for p in posts:
        at = str(p.get('at') or '')[:10]
        if p.get('status') == 'unreconcilable':
            continue
        # Only the entries that are still waiting to be confirmed: 'posted' means the post call was accepted at the
        # time and 'pulled'/'refused' are closed. Rewriting those would hide a real event behind a shrug.
        if at and at < cutoff and p.get('status') in ('scheduled', 'attempting'):
            p['prior_status'] = p.get('status')
            p['status'] = 'unreconcilable'
            p['unreconcilable_reason'] = ('booked before %s and never confirmed; the platform cannot confirm a slot '
                                          'that old, so this entry is neither a success nor a failure' % cutoff)
            marked.append(p)
        else:
            skipped.append(p)
    dates = sorted(str(p.get('at') or '')[:10] for p in marked)
    print('marked %d entries unreconcilable, %d left alone' % (len(marked), len(skipped)))
    if dates:
        print('date range: %s .. %s' % (dates[0], dates[-1]))
        print('prior statuses: %s' % dict(Counter(p.get('prior_status') for p in marked)))
    if not dry:
        json.dump(led, open(PATH, 'w'), indent=2)
        print('wrote ' + PATH)
    return 0


if __name__ == '__main__':
    sys.exit(main())
