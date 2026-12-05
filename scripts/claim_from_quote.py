"""Deterministic claim-from-quote ledger (pk 2026-12-03 'We need unlimited topic',
design reviewed by z-ai/glm-5.3-flash via API, free tier).

Claim-from-quote instead of quote-for-claim: every ledger claim's text is a token
span that appears VERBATIM in the verified quotes of 2+ distinct sources, so the
claim passes strict_evidence.full_quote_support by construction. No model request,
no network: pages arrive already fetched and quotes were already verified by the
pre-model gate. When no such span exists the caller skips the topic BEFORE spending
model calls - a topic with no verbatim cross-source proposition cannot honestly
produce one, so repairing with the model only burns budget (observed 2026-12-03:
4 topics x 3 calls burned, 0 stories, run 47088179221). Gates unchanged.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
import re
from verbatim_support import _pair_spans
from strict_evidence import full_quote_support, tokens as strict_tokens
from fact_rules import check_fact

MIN_SPAN_TOKENS = 5
MAX_CLAIMS = 8

_STRICT_WORD = re.compile(r"[a-z]+(?:'[a-z]+)?|\d+(?:\.\d+)?")


def _tokens(text):
    # the same tokenization the evidence gate uses, so spans are gate-native
    # ('8848.86' stays one token and can live inside a span).
    return strict_tokens(text)


def _slice_span(quote, span_tokens):
    """Original-quote substring covering the span token sequence, so decimals and
    punctuation survive ('8848.86' never becomes '8848 86'). None when not found."""
    want = list(span_tokens)
    matches = [(m.group(0), m.start(), m.end())
               for m in _STRICT_WORD.finditer((quote or '').lower().replace('\u2019', "'"))]
    toks = [m[0] for m in matches]
    n = len(want)
    for i in range(len(toks) - n + 1):
        if toks[i:i + n] == want:
            return quote[matches[i][1]:matches[i + n - 1][2]]
    return None


def _claim_errors(topic, text, src_pair, pages_by_url):
    """The exact production checks: pack-audit quote/number/ownership rules plus the
    2-source verbatim full-proposition gate. A deterministic claim ships only when
    both pass, so it is accepted by construction, never assumed."""
    sources = [{'org': s.get('org') or s.get('publisher') or '', 'url': s['url'], 'quotes': [q]}
               for s, q in src_pair]
    errors, _ = check_fact({'topic': topic, 'claim': text, 'sources': sources}, pages_by_url)
    errors += full_quote_support(text, [q for _, q in src_pair], min_quotes=2)
    return errors


def _has_digit(text):
    return any(ch.isdigit() for ch in text)


def _topic_terms(topic):
    return {t for t in re.findall(r'[a-z]{4,}', (topic or '').lower())
            if t not in {'what', 'when', 'does', 'make', 'makes', 'that', 'this', 'with', 'your', 'have'}}


def build_ledger(fact, pages, min_tokens=MIN_SPAN_TOKENS, max_claims=MAX_CLAIMS, extra_quotes=None):
    """fact: a fact-pack entry with claims[].sources[] carrying verified quotes.
    pages: [{'url':..., 'text':...}] already fetched. Returns {'topic','claims'}
    with claims sourced from 2 distinct source quotes sharing a verbatim span,
    or None when nothing qualifies. Claims are longest/digit-bearing spans first."""
    fetched = {p.get('url') for p in pages if p.get('url')}
    pages_by_url = {p['url']: {'status': 'ok', 'text': p.get('text', '')} for p in pages if p.get('url')}
    claims, seen = [], set()

    def add_claim(topic, text, pair):
        """pair: ((src_a, quote_a), (src_b, quote_b)) with src dicts carrying url+org/publisher."""
        # Dedupe on the same normalized key validate_ledger uses, not the raw span:
        # case/punctuation variants of one span are one fact (2026-12-05 GLM option 4).
        key = re.sub(r'\W+', ' ', text.lower()).strip()
        if key in seen or len(claims) >= max_claims:
            return False
        if _claim_errors(topic, text, pair, pages_by_url):
            return False
        seen.add(key)
        (sa, qa), (sb, qb) = pair
        claims.append({'id': 'c%d' % (len(claims) + 1), 'text': text, 'sources': [
            {'publisher': sa.get('org') or sa.get('publisher') or '', 'url': sa['url'], 'quote': qa},
            {'publisher': sb.get('org') or sb.get('publisher') or '', 'url': sb['url'], 'quote': qb}]})
        return True

    # Pass 1 (widest): spans shared by ANY two fetched-page sentences from distinct
    # sources. The fetched quote bank covers every bounded sentence on each page, so a
    # number both sources state in shared words is found even when the pack's stored
    # quotes phrase it differently (2026-12-03 dead topics: stored pairs shared 0 spans).
    terms = _topic_terms(fact.get('topic', ''))
    if extra_quotes:
        by_url = {}
        for e in extra_quotes:
            if e.get('url') in fetched and e.get('quote'):
                by_url.setdefault(e['url'], []).append(e)
        urls = sorted(by_url)
        cands = []
        for x in range(len(urls)):
            for y in range(x + 1, len(urls)):
                for ex in by_url[urls[x]]:
                    for ey in by_url[urls[y]]:
                        tx, ty = _tokens(ex['quote']), _tokens(ey['quote'])
                        for span in _pair_spans(tx, ty, min_tokens):
                            text = _slice_span(ex['quote'], span)
                            if text and (_has_digit(text) or terms & set(_tokens(text))):
                                cands.append(((_has_digit(text), len(span)), text,
                                              ({'org': ex.get('publisher', ''), 'url': ex['url']}, ex['quote']),
                                              ({'org': ey.get('publisher', ''), 'url': ey['url']}, ey['quote'])))
        cands.sort(key=lambda c: (-c[0][0], -c[0][1]))
        for _, text, pa, pb in cands:
            add_claim(fact.get('topic', ''), text, (pa, pb))
            if len(claims) >= max_claims:
                break
    for c in fact.get('claims', []):
        srcs = [s for s in c.get('sources', [])
                if s.get('url') in fetched and s.get('quotes')]
        best = None
        for x in range(len(srcs)):
            for y in range(x + 1, len(srcs)):
                if srcs[x]['url'] == srcs[y]['url']:
                    continue
                for qx in srcs[x]['quotes']:
                    for qy in srcs[y]['quotes']:
                        for span in _pair_spans(_tokens(qx), _tokens(qy), min_tokens):
                            text = _slice_span(qx, span)
                            if not text:
                                continue
                            rank = (_has_digit(text), len(span))
                            if best is None or rank > best[0]:
                                best = (rank, text, (srcs[x], qx), (srcs[y], qy))
        if not best:
            continue
        _, text, (sa, qa), (sb, qb) = best
        add_claim(fact.get('topic', ''), text, ((sa, qa), (sb, qb)))
    if not claims:
        return None
    return {'topic': fact.get('topic', ''), 'claims': claims}
