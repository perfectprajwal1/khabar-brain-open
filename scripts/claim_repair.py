"""Repair a claim that fails the evidence bar by rewriting it strictly from its own verified quote.

main 2026-12-11: the bar does not move. A pack claim that cannot pass strict_evidence does not ship, but the
material gets fixed rather than the gate. The repair is deterministic and has no model in it: the claim text
becomes a sentence that is already in its own verified quote, chosen as the sentence that carries the claim's
numbers and the most of its proposition tokens. That is a rewrite to the source's own words, so a claim that
passes afterwards is supported by construction.

If no sentence of the quote carries the claim's numbers, the claim cannot be repaired and is dropped. A fact that
loses too many claims to fill the body does not ship, and that is a supply outcome, not an error.
"""
from __future__ import annotations

import re

import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parent.parent / 'validator'))
from fact_rules import check_fact
from strict_evidence import full_quote_support_paraphrase, proposition_tokens
from source_quotes import claim_quotes, quotes_of


def _sentences(text: str) -> list[str]:
    parts = re.split(r'(?<=[.!?])\s+', (text or '').strip())
    return [p.strip() for p in parts if len(p.strip()) > 20]


def _numbers(text: str) -> set[str]:
    """The numbers a text states, normalised: trailing punctuation dropped, thousands commas removed, so 206 in a
    sentence and 206. at the end of one are the same number."""
    out = set()
    for m in re.findall(r'\d[\d,.]*', text or ''):
        m = m.rstrip('.,').replace(',', '')
        if m:
            out.add(m)
    return out


# A rewrite that keeps the gate happy but loses the claim's meaning is worse than dropping the claim. The repaired
# sentence has to carry most of the claim's own proposition tokens, not merely pass the support check.
MIN_OVERLAP = 0.6


def ledger_errors(claim: dict, topic: str = '') -> list[str]:
    """The same checks the ledger applies to one claim: the fact rules per source, then the support check.

    The repair used to test only the support check, so a claim that failed a different rule (a number its source
    does not quote, a superlative its quote does not state) was kept and the ledger refused it afterwards. Run
    48752917674 showed three pack facts failing exactly that way.
    """
    sources = [s for s in (claim.get('sources') or []) if quotes_of(s)]
    if not sources:
        return ['no quoted source']
    pages = {}
    for i, s in enumerate(sources):
        key = s.get('url') or ('src%d' % i)
        pages[key] = {'status': 'ok', 'text': ' '.join(quotes_of(s))}
    e, _w = check_fact({'topic': topic, 'claim': claim.get('text', ''),
                        'sources': [{'org': s.get('publisher', ''), 'url': s.get('url') or ('src%d' % i),
                                     'quotes': quotes_of(s)} for i, s in enumerate(sources)]}, pages)
    quotes = claim_quotes(claim)
    e = list(e) + list(full_quote_support_paraphrase(claim.get('text', ''), quotes, min_quotes=1,
                                                     allow_reorder=True, topic=topic))
    # Two ledger rules are out of scope for a single sentence: the two-source minimum and the page fetch are
    # properties of the whole claim in the ledger, not of whether this wording is supported by this quote. They
    # stay enforced by validate_ledger; the repair only judges the wording.
    out_of_scope = ('needs 2 or more sources', 'page not fetched', 'UNVERIFIED')
    return [str(x) for x in e if not any(k in str(x) for k in out_of_scope)]


def repair(claim: dict, topic: str = '') -> tuple[dict | None, str]:
    """(repaired claim, note). The claim is returned unchanged when it already passes the bar."""
    text = (claim.get('text') or '').strip()
    quotes = claim_quotes(claim)
    if not text or not quotes:
        return None, 'no text or no quote to repair from'
    # The ledger applies more than the support check: every number a claim states must appear in its own quotes.
    # A claim whose numbers are not in its sources cannot be repaired by rewording, because the rewrite would have
    # to invent them (run 48750804535: bengal-tiger-india wanted 100 and 2500, nepal-flag-unique wanted 1962).
    missing = _numbers(text) - _numbers(' '.join(quotes))
    if missing:
        return None, 'claim states numbers its own quotes do not: %s' % ', '.join(sorted(missing))
    if not ledger_errors(claim, topic):
        return claim, 'already passes'
    wanted = _numbers(text)
    best, best_score = None, 0.0
    claim_tokens = set(proposition_tokens(text))
    for q in quotes:
        for s in _sentences(q):
            if wanted and not wanted <= _numbers(s):
                continue
            score = len(claim_tokens & set(proposition_tokens(s))) / max(1, len(claim_tokens))
            candidate = dict(claim)
            candidate['text'] = s
            candidate['sources'] = [{'publisher': 'q', 'url': 'q', 'quotes': [q]}]
            if score >= MIN_OVERLAP and score > best_score and not ledger_errors(candidate, topic):
                best, best_score = s, score
    if not best:
        return None, ('no sentence in its own quote both carries the claim and keeps enough of its meaning, so it '
                      'cannot be rewritten')
    out = dict(claim)
    out['text'] = best
    out['repaired_from'] = text
    check = dict(out)
    check['sources'] = [{'publisher': 'q', 'url': 'q', 'quotes': [best]}]
    if ledger_errors(check, topic):
        return None, 'rewrite still fails the bar'
    return out, 'repaired to a sentence from its own quote'


def repair_ledger(claims: list[dict], topic: str = '') -> tuple[list[dict], list[dict]]:
    """(kept claims, repair log). One pass, no retries, no model.

    main 2026-12-11: a claim with more than one quoted source is left alone. The ledger requires every source to
    support the claim on its own, so rewriting a claim to one source's sentence makes it fail the other source by
    construction: five runs failed the same pack facts that way. The repair keeps earning its place on
    single-source claims, where it absorbed the claim-check failures (71 to 2), and the multi-source pack claims
    are rebuilt from their sources instead.
    """
    kept, log = [], []
    for c in claims:
        if len([s for s in (c.get('sources') or []) if quotes_of(s)]) > 1:
            kept.append(c)
            log.append({'id': c.get('id'), 'note': 'multi-source claim left as written; the pack is rebuilt from '
                                                  'its sources rather than reworded',
                        'from': (c.get('text') or '')[:160], 'to': (c.get('text') or '')[:160]})
            continue
        fixed, note = repair(c, topic)
        log.append({'id': c.get('id'), 'note': note,
                    'from': (c.get('text') or '')[:160],
                    'to': (fixed or {}).get('text', '')[:160]})
        if fixed:
            kept.append(fixed)
    return kept, log
