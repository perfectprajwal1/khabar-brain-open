"""The write stage's pre-model admission rule for facts (pk 2026-12-04 'Fix km brain').

A fact is accepted when 2 INDEPENDENT sources each carry their OWN verbatim quote for
it - shared wording across sources is NOT required. Independence means distinct owner
groups, the same notion fact_rules.owner() uses. Verbatim means the normalised quote is
a substring of the normalised fetched page, the same check fact_rules applies.

This module is the SINGLE definition shared by the write stage (brain.py, before any
model call) and discovery (writable_problems), so an admitted candidate is one the
write stage accepts - the 2026-12-04 M01 mismatches (runs 47254888848, 47264443374)
came from discovery and the write stage judging different things.

Nothing here replaces another gate: verbatim, numbers, quantifiers, scope, owner-group
diversity, near-identical-wording, drift, PG and banned words all still fire in their
own stages (fact_rules.check_fact per claim, validate_ledger on the built ledger,
content_drift and viral_rules on the script).
"""
import fact_rules


def _quoted_sources(entry, pages):
    """Sources of one fact/claim carrying at least one quote that is verbatim in its page."""
    out = []
    for s in entry.get('sources', []):
        u = s.get('url', '')
        pg = pages.get(u)
        if not pg or pg.get('status') != 'ok':
            continue
        txt = fact_rules.norm(pg.get('text', ''))
        qs = s.get('quotes') or ([s['quote']] if s.get('quote') else [])
        if any(isinstance(q, str) and 20 <= len(q) <= 220 and fact_rules.norm(q) in txt for q in qs):
            out.append(s)
    return out


def _independent(srcs):
    seen = set()
    for s in srcs:
        o = fact_rules.owner(s.get('url', ''))
        if o not in seen:
            seen.add(o)
    return seen


def fact_writable(F, pages, min_sources=2):
    """None when the fact satisfies the write-stage admission rule, else the problem.
    Tier B (pk 2026-12-04 fallback ladder): a claim whose quote-bearing support is ONE
    official whitelisted page (fact_rules.single_official) stands on that page alone;
    the writer speaks it with attribution ('NASA says ...')."""
    if not F:
        return 'no fact supplied'
    claims = F.get('claims') or []
    probes = [{'id': F.get('id', '?'), 'sources': F.get('sources', [])}]
    probes += [{'id': c.get('id', '?'), 'sources': c.get('sources', [])} for c in claims]
    for p in probes:
        quoted = _quoted_sources(p, pages)
        owners = _independent(quoted)
        if len(owners) < min_sources and not fact_rules.single_official(quoted):
            return ('%s: fewer than %d independent sources carry their own verbatim quote '
                    '(found %d)' % (p['id'], min_sources, len(owners)))
    return None
