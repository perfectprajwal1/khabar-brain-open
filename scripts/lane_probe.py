"""Check the researcher lanes from a runner: does each Wikipedia category exist and hold articles?

pk 2026-12-10 lane change via main. assets/research/lanes.json decides which Wikipedia categories the
researcher draws page titles from. A category name that is wrong or empty silently starves a lane, so
this prints, per lane and category, the member count and two example articles. Read-only.
"""
import json
import sys
import time
import urllib.parse
import urllib.request

ROOT_LANES = 'assets/research/lanes.json'
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36 khabar-brain-lane-probe'


def members(cat, tries=3):
    url = ('https://en.wikipedia.org/w/api.php?action=query&list=categorymembers&cmtitle=%s'
           '&cmlimit=500&format=json' % urllib.parse.quote('Category:' + cat))
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=20) as r:
                d = json.loads(r.read().decode('utf-8', 'replace'))
            rows = d.get('query', {}).get('categorymembers', [])
            return [x['title'] for x in rows if x.get('ns') == 0], None
        except Exception as e:
            err = '%s: %s' % (type(e).__name__, str(e)[:80])
            time.sleep(1.5 * (n + 1))
    return [], err


def main(out='lane_probe.json'):
    lanes = json.loads(open(ROOT_LANES, encoding='utf-8').read())['lanes']
    report = []
    for lane, spec in lanes.items():
        for cat in spec.get('categories', []):
            arts, err = members(cat)
            row = {'lane': lane, 'weight': spec.get('weight'), 'category': cat,
                   'articles': len(arts), 'examples': arts[:2], 'error': err}
            report.append(row)
            print('%-8s %-6s %-40s articles=%-4d %s%s' % (lane, spec.get('weight'), cat, len(arts),
                                                          ', '.join(arts[:2])[:70], (' ERR ' + err) if err else ''))
            time.sleep(0.6)
    with open(out, 'w', encoding='utf-8') as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    live = sum(1 for r in report if r['articles'])
    print('lane probe: %d of %d categories hold articles' % (live, len(report)))
    return 0


if __name__ == '__main__':
    sys.exit(main(*(sys.argv[1:] or [])))
