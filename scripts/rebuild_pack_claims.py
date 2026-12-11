"""Rebuild every fact's claims from the sentences its own sources actually state.

main 2026-12-11: the ledger requires each claim to be carried by each of its sources on its own, numbers and
negation included. The pack's claims were written as summaries, so a claim can state a number that appears in
neither quote, and no rewording can fix that. So the material is rebuilt: each claim becomes a verbatim span that
two independent sources share, built by claim_from_quote.build_ledger, and a fact whose sources disagree on the
numbers is dropped rather than reconciled by wording.

Resumable: results accumulate in the output file, and facts already done are skipped.
Usage: rebuild_pack_claims.py [--out /tmp/pack_rebuild.json] [--only ID] [--limit N]
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / 'scripts'))
sys.path.insert(0, str(HERE / 'validator'))
import sourcepack  # noqa: E402
import fetched_quote_bank  # noqa: E402
from claim_from_quote import build_ledger  # noqa: E402

UA = {'User-Agent': 'KhabarBrain/1.0 (https://github.com/perfectprajwal1/khabar-brain-open; contact via repo issues)'}
PACK = HERE / 'assets/facts/fact_pack.json'


def page(url, org):
    try:
        raw = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15).read().decode('utf-8', 'replace')
    except Exception as e:
        return {'url': url, 'publisher': org, 'text': '', 'status': str(e)[:60]}
    p = sourcepack.T()
    p.feed(raw)
    text = re.sub(r'\s+', ' ', ' '.join(sourcepack.norm(x) for x in ''.join(p.o).split('\n') if len(sourcepack.norm(x)) > 25))
    return {'url': url, 'publisher': org, 'text': text, 'status': 'ok'}


def rebuild(fact):
    sources = list(fact.get('sources') or [])
    for c in fact.get('claims') or []:
        sources.extend(c.get('sources') or [])
    urls = {}
    for s in sources:
        u = s.get('url')
        if u and u not in urls:
            urls[u] = s.get('org') or s.get('publisher') or ''
    pages = [page(u, o) for u, o in urls.items()]
    ok = [p for p in pages if p['status'] == 'ok' and p['text']]
    if len(ok) < 2:
        return None, 'only %d of %d sources fetch as real text' % (len(ok), len(pages))
    bank = fetched_quote_bank.quote_bank(ok)
    ledger = build_ledger(fact, ok, extra_quotes=bank.values())
    if not ledger or len(ledger.get('claims') or []) < 2:
        n = len((ledger or {}).get('claims') or [])
        return None, 'no two verbatim claims shared across its sources (%d found)' % n
    return ledger, 'ok: %d claims' % len(ledger['claims'])


def main():
    out = Path(sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else '/tmp/pack_rebuild.json')
    only = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else None
    limit = int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else 10 ** 6
    res = json.loads(out.read_text()) if out.exists() else {'facts': {}}
    pack = json.loads(PACK.read_text())['facts']
    done = 0
    for fact in pack:
        fid = fact['id']
        if only and fid != only:
            continue
        if fid in res['facts'] or done >= limit:
            continue
        ledger, why = rebuild(fact)
        res['facts'][fid] = {'kept': bool(ledger), 'reason': why,
                             'claims': [{'text': c['text'], 'sources': c['sources']} for c in (ledger or {}).get('claims', [])]}
        out.write_text(json.dumps(res, indent=1, ensure_ascii=False))
        print('%-28s %s' % (fid, why), flush=True)
        done += 1
    kept = sum(1 for v in res['facts'].values() if v['kept'])
    print('done: %d facts recorded, %d kept, %d dropped' % (len(res['facts']), kept, len(res['facts']) - kept))


if __name__ == '__main__':
    main()
