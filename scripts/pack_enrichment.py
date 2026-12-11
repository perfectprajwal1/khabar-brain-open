"""How much material does each fact in the pack actually carry, and how far short is it?

main 2026-12-11, option C: the writer must never be asked for more facts than the ledger holds. Measured today, the
topics reaching the writer carried 1, 1, 2, 2, 3, 3, 6 distinct propositions against the six body lines the prompt
asks for, and the writer padded to reach the length, which the pre-voice gate then refused.

A fact's material is every distinct factual proposition it carries: its own claim lines, plus every verbatim quote
each source supplies. A quote is a proposition the source actually states, so it counts; a claim restating another
claim does not. This module measures the gap per topic and names the topics that cannot support a reel, so the
enrichment work has a list and a number rather than a feeling.

It does not invent propositions and it does not touch the evidence gates: a quote still has to be verified by
scripts/verify_facts.py before it becomes a claim.
"""
from __future__ import annotations

import json
from pathlib import Path

REQUIRED = 6      # the body lines the prompt asks for: 8 lines minus hook and takeaway


def _norm(text: str) -> str:
    return ' '.join((text or '').lower().split())


def _distinct(texts) -> list[str]:
    seen: list[set[str]] = []
    out: list[str] = []
    for t in texts:
        toks = set(_norm(t).split())
        if not toks:
            continue
        if any(len(toks & s) / max(1, len(toks | s)) > 0.8 for s in seen):
            continue
        seen.append(toks)
        out.append(t)
    return out


def propositions(fact: dict) -> list[str]:
    """Every distinct proposition a fact carries: its claim lines and every verbatim source quote."""
    texts = []
    if fact.get('claim'):
        texts.append(fact['claim'])
    for c in fact.get('claims') or []:
        # a claim in the pack is {id, text, sources}; an older pack may carry bare strings
        texts.append(c.get('text') if isinstance(c, dict) else c)
        if isinstance(c, dict):
            for src in c.get('sources') or []:
                texts.extend(src.get('quotes') or [])
    for s in fact.get('sources') or []:
        texts.extend(s.get('quotes') or [])
    return _distinct(texts)


def shortfall(fact: dict, required: int = REQUIRED) -> dict:
    n = len(propositions(fact))
    return {'id': fact.get('id'), 'topic': fact.get('topic'), 'have': n, 'required': required,
            'short': max(0, required - n)}


def plan(pack: dict, required: int = REQUIRED) -> dict:
    """The enrichment list for a whole pack: which topics are short, by how much, and the totals."""
    facts = pack.get('facts') or []
    rows = [shortfall(f, required) for f in facts]
    rows.sort(key=lambda r: (-r['short'], r['id'] or ''))
    short = [r for r in rows if r['short'] > 0]
    return {'facts': len(rows), 'ready': len(rows) - len(short), 'short': len(short),
            'propositions_total': sum(r['have'] for r in rows),
            'propositions_needed': required * len(rows),
            'rows': rows}


def load(path) -> dict:
    return json.loads(Path(path).read_text())


if __name__ == '__main__':
    import sys
    p = plan(load(sys.argv[1] if len(sys.argv) > 1 else 'assets/facts/fact_pack.json'))
    print('%d facts: %d ready, %d short, %d propositions against %d needed'
          % (p['facts'], p['ready'], p['short'], p['propositions_total'], p['propositions_needed']))
    for r in p['rows']:
        print('  %-28s %d/%d%s' % (r['id'], r['have'], r['required'], '  SHORT %d' % r['short'] if r['short'] else ''))
