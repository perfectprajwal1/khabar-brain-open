"""Claim-derived reel topic (pk 2026-12-05 'yes 1', GLM audit option 1).

Until today the reel's topic string was the discovery string verbatim, and
content_drift.check_topic anchored the script to it (the onion-style guard: the
script must address the topic discovery promised). On the discovered path the
topic is now derived from the ledger's VERIFIED claim sentences - the words the
reel is actually allowed to say - and the discovery string survives as logged
metadata ('discovery_topic' in research.json and expanded-ledger.json).

Two rules keep this honest:
- derive only from the composer's spoken subset (the hook claim by
  fact_composer._score plus the first 5 others, max_body=5): a word living only
  in an unspoken claim would fail topic coverage after render;
- the derived label must share at least one content word with the discovery
  string. Zero overlap means the verified claims are about something other than
  what discovery promised - the onion case one level up - and the fact drops.

The label is built from quote words only; nothing is invented.
"""
import content_drift


def spoken_subset(claims, max_body=5):
    """Exactly the claims fact_composer.compose speaks: the hook claim by _score
    (ledger order wins ties), then the first max_body others in ledger order."""
    from fact_composer import _score
    claims = [c for c in claims if c.get('text')]
    if not claims:
        return []
    hook = max(claims, key=_score)
    return [hook] + [c for c in claims if c.get('id') != hook.get('id')][:max_body]


def overlap_words(discovery_topic, claim_text):
    dwords, _ = content_drift._content_words(discovery_topic or '')
    cwords, _ = content_drift._content_words(claim_text or '')
    # Inflections of a word are the same content word, exactly as
    # content_drift._covered already treats them: an excerpted quote that says
    # 'poops' still addresses a topic promising 'poop'. Stemmed both sides.
    _s = content_drift._stem
    cstems = {_s(w) for w in cwords}
    return {w for w in dwords if w in cwords or _s(w) in cstems}


def derive_topic(discovery_topic, claims, max_body=5, max_words=12):
    """Returns the derived topic string, or None when no spoken claim shares a
    content word with the discovery topic. The label is the highest-overlap
    spoken claim's own words, clipped at a clause boundary when long."""
    subset = spoken_subset(claims, max_body)
    if not subset:
        return None
    best = max(subset, key=lambda c: len(overlap_words(discovery_topic, c['text'])))
    if not overlap_words(discovery_topic, best['text']):
        return None
    words = best['text'].split()
    label = best['text'].strip()
    if len(words) > max_words:
        cut = ' '.join(words[:max_words])
        for sep in (',', ';'):
            if sep in cut:
                cut = cut.split(sep)[0]
        label = cut.strip()
    # Never end the label inside an open parenthesis or on a dangling connector: same
    # trimming rules the composer's own _short uses; only ever drops words.
    from fact_composer import _undangle
    out, depth = [], 0
    for w in label.split():
        depth += w.count('(') - w.count(')')
        if depth > 0:
            break
        out.append(w)
    label = ' '.join(_undangle(out)) if out else label
    return label.rstrip('.,;:') or None
