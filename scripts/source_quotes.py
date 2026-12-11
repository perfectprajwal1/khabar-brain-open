"""One reader for a source's quotes, because a claim's sources carry them in two shapes.

The evidence-ledger shape is {'quote': 'sentence'}. The pack and discovery shape is {'quotes': ['sentence', ...]}.
2026-12-11: validate_ledger read only the first shape, so every pack claim reached the gate with empty strings and
was refused for a paraphrase it never made. Several gates already carried their own copy of the tolerant expression
and several did not. This is the one copy; every gate reads quotes through it.
"""
from __future__ import annotations


def quotes_of(source: dict) -> list[str]:
    """Every non-empty quote a single source carries, in either shape."""
    if not isinstance(source, dict):
        return []
    out = [q for q in (source.get('quotes') or []) if isinstance(q, str) and q.strip()]
    one = source.get('quote')
    if isinstance(one, str) and one.strip():
        out.append(one)
    return out


def claim_quotes(claim: dict) -> list[str]:
    """Every quote behind a claim, from all of its sources, deduplicated in order."""
    seen, out = set(), []
    for s in (claim.get('sources') or []):
        for q in quotes_of(s):
            if q not in seen:
                seen.add(q)
                out.append(q)
    return out


def fact_quotes(fact: dict) -> list[str]:
    """Every quote behind a fact: its claim sources plus its own top-level sources."""
    out = claim_quotes(fact)
    for s in (fact.get('sources') or []):
        for q in quotes_of(s):
            if q not in out:
                out.append(q)
    return out
