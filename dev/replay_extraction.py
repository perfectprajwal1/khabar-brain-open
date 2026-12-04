"""Offline A/B replay of failed discovery candidates: main's extraction vs the
verbatim-hints extraction, same candidates, same fetched pages, same gates.

Usage: python3 dev/replay_extraction.py PROPOSAL_JSON [PROPOSAL_JSON...]
Each PROPOSAL_JSON is a model-requests artifact file whose result holds the
proposal's candidates array. Pages are re-fetched live (cached in
/tmp/replay-pages.json). LLM calls go through the repo's llm.py; set
GEMINI_API_KEY / NVIDIA_API_KEY / GROQ_API_KEY in the environment.

Prints one line per candidate per impl and a final admit-count comparison.
Not part of the production chain: dev tooling only."""
import hashlib
import importlib.util
import json
import os
import sys
import time

CACHE = '/tmp/replay-pages.json'


def load_df(name, scripts_dir):
    sys.path.insert(0, scripts_dir)
    spec = importlib.util.spec_from_file_location(name, os.path.join(scripts_dir, 'discover_facts.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def proposed_candidates(paths):
    out, seen = [], set()
    for p in paths:
        d = json.load(open(p))
        res = d.get('result')
        if isinstance(res, str):
            res = json.loads(res)
        for c in (res or {}).get('candidates', []):
            if c.get('id') and c['id'] not in seen:
                seen.add(c['id'])
                out.append(c)
    return out


def run_pipeline(df, cand0, fetch_cache):
    """The discover() post-proposal stages for one candidate. Returns (verdict, detail)."""
    cand = json.loads(json.dumps(cand0))
    P = df.shape_problems(cand, set(), [])
    if P:
        return 'reject:shape', '; '.join(P)[:80]
    wt = (cand.get('wiki_title') or '').strip()
    if wt:
        wsrc = {'org': 'Wikipedia', 'url': df.wiki_url(wt)}
        cand['sources'] = [wsrc] + cand.get('sources', [])
        for c in cand.get('claims', []):
            c['sources'] = [wsrc] + c.get('sources', [])
    # fetch_pages with a live-fetch cache
    urls = list(dict.fromkeys(s['url'] for s in cand.get('sources', []) + [s for c in cand.get('claims', []) for s in c.get('sources', [])]))
    pages = {}
    for u in urls:
        if u in fetch_cache:
            pages[u] = fetch_cache[u]
            continue
        try:
            pages[u] = {'status': 'ok', 'text': df.fetch(u)}
        except Exception as exc:
            pages[u] = {'status': type(exc).__name__ + ': ' + str(exc)[:80], 'text': ''}
        fetch_cache[u] = pages[u]
    if wt:
        df.enrich_from_wiki(cand, pages, wt)
        if sum(1 for p in pages.values() if p['status'] == 'ok' and len(p['text']) > 400) < 2:
            df.enrich_from_wiki(cand, pages, wt, domains=None, limit=8)
    df._append_ok_sources(cand, pages)
    for u, pg in pages.items():
        if u not in fetch_cache:
            fetch_cache[u] = pg
    P = df.extract_quotes(cand, pages)
    if P:
        return 'reject:extraction', '; '.join(P)[:80]
    P = df.audit_fact(cand)
    if P:
        return 'reject:offline-audit', '; '.join(P)[:80]
    E = df.live_problems(cand, pages)
    if E:
        return 'reject:live-evidence', '; '.join(E)[:80]
    W = df.writable_problems(cand, pages)
    if W:
        return 'reject:writable', '; '.join(W)[:80]
    return 'ADMIT', ''


def main():
    paths = sys.argv[1:]
    if not paths:
        raise SystemExit(__doc__)
    here = os.path.dirname(os.path.abspath(__file__))
    df_new = load_df('df_new', os.path.join(here, '..', 'scripts'))
    df_old = load_df('df_old', os.path.join('/tmp/kbo-main', 'scripts'))
    for df in (df_new, df_old):
        df._RESOLVED.clear()
    fetch_cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    cands = proposed_candidates(paths)
    print('candidates:', len(cands))
    summary = {'old': 0, 'new': 0}
    for c in cands:
        for name, df in (('old', df_old), ('new', df_new)):
            try:
                verdict, detail = run_pipeline(df, c, fetch_cache)
            except Exception as exc:
                verdict, detail = 'error:' + type(exc).__name__, str(exc)[:80]
            summary[name] += verdict == 'ADMIT'
            print('%-24s %-3s %-22s %s' % (c['id'][:24], name, verdict, detail))
            json.dump(fetch_cache, open(CACHE, 'w'))
    print('ADMITTED: old=%d new=%d of %d' % (summary['old'], summary['new'], len(cands)))


if __name__ == '__main__':
    main()
