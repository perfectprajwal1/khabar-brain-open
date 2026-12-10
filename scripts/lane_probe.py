"""Check the researcher lanes from a runner, through the same code the pipeline uses.

pk 2026-12-10 lane change via main. assets/research/lanes.json decides which Wikipedia categories the
researcher draws page titles from, and research_signals.category_titles is what actually turns a
category into candidate titles (direct members plus one level of subcategories). A category name that
is wrong or empty silently starves a lane, so this calls that exact function and prints the title count
and two examples per category. Read-only; it never banks a fact.
"""
import json
import sys

sys.path.insert(0, 'scripts')
import research_signals as rs

ROOT_LANES = 'assets/research/lanes.json'


def main(out='lane_probe.json'):
    lanes = json.loads(open(ROOT_LANES, encoding='utf-8').read())['lanes']
    report = []
    for lane, spec in lanes.items():
        for cat in spec.get('categories', []):
            try:
                titles = rs.category_titles(cat)
                err = None
            except Exception as e:
                titles, err = [], '%s: %s' % (type(e).__name__, str(e)[:80])
            row = {'lane': lane, 'weight': spec.get('weight'), 'category': cat,
                   'titles': len(titles), 'examples': titles[:2], 'error': err}
            report.append(row)
            print('%-8s %-6s %-40s titles=%-4d %s%s' % (lane, spec.get('weight'), cat, len(titles),
                                                         ', '.join(titles[:2])[:70], (' ERR ' + err) if err else ''))
    with open(out, 'w', encoding='utf-8') as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    live = sum(1 for r in report if r['titles'])
    per_lane = {}
    for r in report:
        per_lane[r['lane']] = per_lane.get(r['lane'], 0) + r['titles']
    print('lane probe: %d of %d categories yield titles' % (live, len(report)))
    print('lane totals: %s' % per_lane)
    return 0


if __name__ == '__main__':
    sys.exit(main(*(sys.argv[1:] or [])))
