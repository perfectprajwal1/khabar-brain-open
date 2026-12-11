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

2026-12-11 (main, after run 48691787662): the clip used to take the claim's first
12 words, which turned claim c2 of the brine-pool fact into the topic "It exists
inside of the ocean because its very salty water" - half a sentence, opening on a
pronoun, ending on a dependent clause. content_drift.check_topic then demanded
that the script say "because", and the reel died on a gate that was right about a
broken input. A label is now cut at its first subordinating connector, and when
what is left opens on a pronoun or carries fewer than three content words the
label falls back to the discovery topic - still required to share a content word
with the claims, so nothing is invented and the gate keeps its meaning.
"""

PRONOUNS = ('it', 'they', 'this', 'that', 'these', 'those', 'he', 'she', 'we', 'you', 'there')
# A connector that starts a dependent clause: everything after it depends on what came before.
SUBORDINATORS = ('because', 'which', 'while', 'whereas', 'although', 'though', 'since', 'so',
                 'when', 'where', 'who', 'whose', 'that', 'if', 'unless', 'until', 'after', 'before')


def _cut_at_connector(text):
    """The claim up to its first subordinating connector, when at least four words precede it."""
    words = text.split()
    for i, w in enumerate(words):
        if i >= 4 and w.strip(',;:').lower() in SUBORDINATORS:
            return ' '.join(words[:i]).rstrip(',;:')
    return text


def _content_count(label):
    return len(content_drift._content_words(label)[0])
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
    words = _cut_at_connector(best['text'].strip()).split()
    label = ' '.join(words)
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
    label = label.rstrip('.,;:')
    # A fragment that opens on a pronoun or says almost nothing is a quote, not a topic: fall back to the
    # discovery string, which already had to share a content word with these claims to get this far.
    if not label or label.split()[0].lower() in PRONOUNS or _content_count(label) < 3:
        label = (discovery_topic or '').strip().rstrip('.,;:')
        if len(label.split()) > max_words:
            label = ' '.join(label.split()[:max_words]).rstrip('.,;:')
        if not label or _content_count(label) < 2:
            return None
    return label or None
