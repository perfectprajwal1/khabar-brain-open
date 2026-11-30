"""Verbatim cross-source support spans (pk 2026-11-26 'work for story picker',
design reviewed by nvidia/nemotron-3-ultra-550b-a55b via API).

Finds token sequences that appear VERBATIM in the fetched text of 2+ distinct
source pages. These spans are propositions the writer-stage deterministic check
(full_quote_support) can always confirm, because the words are literally present
in the sources. The evidence-stage prompt gets them as anchors so the model
restates anchored spans instead of inventing phrasing no source contains.
Deterministic, no model, no network: pages arrive already fetched.
"""
import re

_WORD = re.compile(r'[a-z0-9]+')


def tokens(text):
    return _WORD.findall((text or '').lower())


def _pair_spans(a, b, min_tokens):
    """Common token subsequences of length >= min_tokens between token lists a and b."""
    grams = {}
    for i in range(len(a) - min_tokens + 1):
        grams.setdefault(tuple(a[i:i + min_tokens]), []).append(i)
    found = []
    covered = [False] * len(b)
    j = 0
    while j <= len(b) - min_tokens:
        g = tuple(b[j:j + min_tokens])
        if g in grams and not covered[j]:
            # extend the match as far as both sides agree
            best = None
            for i in grams[g]:
                k = min_tokens
                while i + k < len(a) and j + k < len(b) and a[i + k] == b[j + k]:
                    k += 1
                if best is None or k > best[1]:
                    best = (i, k)
            i, k = best
            found.append(b[j:j + k])
            for t in range(j, j + k):
                covered[t] = True
            j += k
        else:
            j += 1
    return found


def common_spans(pages, min_tokens=8, limit=12):
    """pages: [{'url':..., 'text':...}, ...]. Returns up to `limit` spans, longest first:
    [{'text': str, 'urls': [url,...]}] where text appears verbatim in every listed url."""
    usable = [p for p in pages if p.get('url') and len(tokens(p.get('text', ''))) >= min_tokens]
    spans = {}
    for x in range(len(usable)):
        for y in range(x + 1, len(usable)):
            for span in _pair_spans(tokens(usable[x]['text']), tokens(usable[y]['text']), min_tokens):
                key = ' '.join(span)
                entry = spans.setdefault(key, {'text': key, 'urls': []})
                for u in (usable[x]['url'], usable[y]['url']):
                    if u not in entry['urls']:
                        entry['urls'].append(u)
    out = [s for s in spans.values() if len(s['urls']) >= 2]
    out.sort(key=lambda s: -len(s['text'].split()))
    return out[:limit]


def filter_by_quotes(spans, quotes, min_tokens=8):
    """Keep only spans whose words also appear (>= min_tokens contiguous) inside 2+
    DISTINCT bank quotes. The writer stage validates claims against bank quotes, not
    raw pages, so an anchor outside every quote cannot save a claim."""
    kept = []
    for s in spans:
        st = s['text'].split()
        hits = set()
        for qi, q in enumerate(quotes):
            qt = tokens(q)
            for i in range(len(st) - min_tokens + 1):
                g = st[i:i + min_tokens]
                if any(qt[j:j + min_tokens] == g for j in range(len(qt) - min_tokens + 1)):
                    hits.add(qi)
                    break
        if len(hits) >= 2:
            kept.append(s)
    return kept
