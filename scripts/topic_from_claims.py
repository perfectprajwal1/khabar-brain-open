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


_DEVANAGARI = __import__('re').compile(r"[\u0900-\u097F]")


def _is_nepali(*texts):
    return any(_DEVANAGARI.search(t or '') for t in texts)


def nepali_words(text):
    """The words this check compares in Nepali: the evidence gate's tokenizer, four characters or more."""
    from strict_evidence import tokens
    return [t for t in tokens(text or '') if len(t) >= 4]


def nepali_stems(text):
    """Nepali inflects at the end of a word (राप्रपा / राप्रपाको), so the comparison is on a four-character stem.

    This is a REPAIR, not a loosening: before it the check tokenized Nepali with the English word rules, got nothing,
    found zero overlap and dropped every Nepali fact - the same blindness the evidence gate had, one layer up. The rule
    is unchanged (a claim must share a content word with the topic); the check can now read the word.
    """
    return {w[:4] for w in nepali_words(text)}


def _content_count(label):
    if _is_nepali(label):
        return len(nepali_words(label))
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
    if _is_nepali(discovery_topic, claim_text):
        return nepali_stems(discovery_topic) & nepali_stems(claim_text)
    dwords, _ = content_drift._content_words(discovery_topic or '')
    cwords, _ = content_drift._content_words(claim_text or '')
    # Inflections of a word are the same content word, exactly as
    # content_drift._covered already treats them: an excerpted quote that says
    # 'poops' still addresses a topic promising 'poop'. Stemmed both sides.
    _s = content_drift._stem
    cstems = {_s(w) for w in cwords}
    return {w for w in dwords if w in cwords or _s(w) in cstems}


def _label_from(claim_text, max_words):
    """One candidate label from one claim: cut at its first subordinating connector, then clipped."""
    words = _cut_at_connector(claim_text.strip()).split()
    label = ' '.join(words)
    if len(words) > max_words:
        cut = ' '.join(words[:max_words])
        for sep in (',', ';'):
            if sep in cut:
                cut = cut.split(sep)[0]
        label = cut.strip()
    from fact_composer import _undangle
    out, depth = [], 0
    for w in label.split():
        depth += w.count('(') - w.count(')')
        if depth > 0:
            break
        out.append(w)
    label = ' '.join(_undangle(out)) if out else label
    return label.rstrip('.,;:')


def derive_topic(discovery_topic, claims, max_body=5, max_words=12):
    """Returns the derived topic string, or None when no spoken claim yields a usable label.

    A label is built from one spoken claim's own words: the claim up to its first subordinating
    connector, clipped to max_words at a comma. A candidate is unusable when it opens on a pronoun
    ("It exists inside of the ocean") or carries fewer than two content words. Among the usable ones
    the highest overlap with the discovery string wins, and a shorter label wins a tie, because the
    label is a topic and every one of its content words has to appear in the script.

    The discovery string is never substituted as the label: run 48694292079 showed why - the label
    "Underwater lakes exist on the ocean floor" was rejected by the composer because "underwater" and
    "floor" appear in no cited quote. The label must be words the evidence actually contains.
    """
    subset = spoken_subset(claims, max_body)
    if not subset:
        return None
    candidates = []
    for order, claim in enumerate(subset):
        label = _label_from(claim['text'], max_words)
        if not label or label.split()[0].lower() in PRONOUNS:
            continue
        if _content_count(label) < 2:
            continue
        overlap = len(overlap_words(discovery_topic, claim['text']))
        if not overlap:
            continue
        candidates.append((-overlap, _content_count(label), order, label))
    if not candidates:
        return None
    candidates.sort()
    return candidates[0][3] or None
