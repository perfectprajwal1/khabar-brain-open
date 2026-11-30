#!/usr/bin/env python3
"""Fetch every source page of assets/facts/fact_pack.json and apply validator/fact_rules.py. No model calls.
Usage: verify_facts.py [--only ID] [--out assets/facts/verification.json]
A fact with any page that is not fetched as real text (403/405/429/timeout) is UNVERIFIED and not approved. Exit 2 if any fact fails."""
import json, re, sys, hashlib, datetime, urllib.request
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / 'validator')); sys.path.insert(0, str(HERE / 'scripts'))
import fact_rules, sourcepack
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36'}


def page(url):
    try:
        raw = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode('utf-8', 'replace')
    except Exception as e:
        return {'status': str(e)[:80], 'text': ''}
    p = sourcepack.T(); p.feed(raw)
    return {'status': 'ok', 'text': re.sub(r'\s+', ' ', ' '.join(sourcepack.norm(x) for x in ''.join(p.o).split('\n') if len(sourcepack.norm(x)) > 25))}


def main():
    only = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else None
    outp = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else str(HERE / 'assets/facts/verification.json')
    pack = json.loads((HERE / 'assets/facts/fact_pack.json').read_text())
    res, bad = [], 0
    for f in pack['facts']:
        if only and f['id'] != only: continue
        sources = f['sources'] + [s for c in f.get('claims', []) for s in c['sources']]
        pages = {u: page(u) for u in dict.fromkeys(s['url'] for s in sources)}
        E, W = fact_rules.check_fact(f, pages)
        for c in f.get('claims', []):      # every claim the brain may use is checked against the live pages too
            e2, w2 = fact_rules.check_fact({'topic': f['topic'], 'claim': c['text'], 'sources': c['sources']}, pages)
            E += ['claim %s: %s' % (c['id'], e) for e in e2]; W += w2
        res.append({'id': f['id'], 'approved': not E, 'errors': E, 'warnings': W, 'checked_at': datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'),
                    'pages': {u: {'status': p['status'], 'chars': len(p['text']), 'sha256': hashlib.sha256(p['text'].encode()).hexdigest()[:16]} for u, p in pages.items()}})
        bad += bool(E)
        print(('PASS ' if not E else 'FAIL ') + f['id'], *E, sep='\n   ' if E else ' ')
    Path(outp).write_text(json.dumps({'facts': res}, indent=1))
    print(f"{len(res) - bad} approved, {bad} failed")
    sys.exit(2 if bad else 0)


main()
