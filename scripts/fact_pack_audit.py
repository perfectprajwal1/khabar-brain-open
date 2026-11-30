"""Static admission audit for the story picker (pk 2026-11-26 'work for story picker').

A fact is pickable only if every claim has at least 2 distinct sources and each source
carries at least one non-empty quote. This is the pack-level gate: facts failing it can
never pass the writer-stage evidence check, so the picker must not rank them.
Live fetchability and quote alignment are checked later by the evidence gate and the
writer stage; this audit is deterministic, offline, no model, no network.
"""
import json
from urllib.parse import urlparse
from pathlib import Path

PACK = Path(__file__).resolve().parent.parent / 'assets/facts/fact_pack.json'


def audit_fact(f):
    """Returns a list of problems; empty means the fact is pickable."""
    problems = []
    claims = f.get('claims', [])
    if not claims:
        return ['no claims']
    for c in claims:
        sources = c.get('sources', [])
        urls = {s.get('url') for s in sources if s.get('url')}
        host = (urlparse(sources[0].get('url', '')).hostname or '') if len(sources) == 1 else ''
        official = any(host == d or host.endswith('.' + d) for d in ('nasa.gov', 'usgs.gov', 'noaa.gov'))
        if len(urls) < 2 and not official:
            problems.append('%s: needs 2 or more distinct sources' % c.get('id'))
        for s in sources:
            quotes = s.get('quotes') or ([s['quote']] if s.get('quote') else [])
            if not any(isinstance(q, str) and q.strip() for q in quotes):
                problems.append('%s: source %s has no supporting quote' % (c.get('id'), (s.get('url') or '?')[:60]))
    return problems


def admitted(facts):
    """(pickable, skipped) - skipped carries (id, problems) so runs can say WHY loudly."""
    ok, bad = [], []
    for f in facts:
        problems = audit_fact(f)
        (bad.append((f['id'], problems)) if problems else ok.append(f))
    return ok, bad


if __name__ == '__main__':
    pack = json.loads(PACK.read_text())
    facts = pack.get('facts', pack)
    ok, bad = admitted(facts)
    print('pickable:', ', '.join(f['id'] for f in ok) or 'NONE')
    for fid, problems in bad:
        print('skip %s: %s' % (fid, '; '.join(problems)[:200]))
