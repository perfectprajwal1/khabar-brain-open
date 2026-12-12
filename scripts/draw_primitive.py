"""Drawn relation primitives: the frozen Nepali trigger lists and the selection rules.

GLM spec 2026-12-11 via main: draw the RELATION the line states, never the subject. No ant, no jaw, no hair. Each
primitive is an abstract relation bound to a frozen set of trigger words, and a card that does not clear every rule
ships type-only and logs the rule that refused it.

The lists below are frozen: changing one changes what the reel draws, so a change needs a test and a note here.

2026-12-11, measured against every past script recoverable on the machine (4 Devanagari scripts, 21 eligible cards):
  direction 3 hits, 2 selected, 2 honest. Kept.
  gate      3 hits, 2 selected, 1 honest. Kept, with the word-start fix below.
  cause     2 hits, 0 selected (one blocked by a hedge phrase, one lost on priority). Kept: pk chose these triggers.
  sequence  3 hits, 2 selected, 1 honest. CUT: both misses were ordinary words ("सुनेपछि" after hearing this,
            "महिनाको अन्तिम दिन" the last day of the month), not stages. A paired marker would be a different
            primitive; it is not this one.
  count     5 hits, 3 selected, 0 honest. CUT: every hit was a vague quantifier (हरेक वर्ष, सबै मानिस, धेरै परिवार).
            Drawing a count asserts a quantity the line never states.
  Of the 9 drawings the old set would have shipped, 3 were honest. That ratio is why the two were cut.

2026-12-11 (main): the lists were widened with the nominal and causative forms of the four relations already
listed (वृद्धि, ह्रास, उकालो, ओरालो, गिरावट, पतन, फैलाव, बढाउ, घटाउ, छोप). No new concept, no change to the hedge
list or to any refusal test. Measured on the 4-script corpus: they fired on zero cards, so coverage did not move
(4 of 25 cards, 16 percent, before and after). Kept because they are the same relations in another grammatical
form, not because they bought coverage. A form that turns out to fire on a line that does not state the relation
comes back out, with a test.

Stems match at the START of a word. Plain substring matching drew a latch on a line about a brine pool, because
"लक" sits inside "पुलको" and inside "खालका", and a sequence on "सुनेपछि" because "पछि" sits inside it. Nepali
inflects at the end of a word (बन्द -> बन्द भएर), so a word-start match still catches every inflection.
"""
from __future__ import annotations

import re

# Frozen Nepali trigger stems. Matched at the start of a word so inflections (बन्द हुन्छ, बन्द भएर) hit.
TRIGGERS: dict[str, tuple[str, ...]] = {
    "gate": ("बन्द", "थुन", "समात", "पक्र", "खोल", "छोड", "फस", "अड्क", "लक", "छोप"),
    "direction": ("बढ", "घट", "फैल", "पुग", "भाग", "उक्ल", "ओर्ल", "सर्क",
                  # 2026-12-12: reversal. "उल्टो दिशामा घुम्छ" (spins in the opposite direction) states a
                  # direction as plainly as "बढ्छ" does, and the direction primitive is an arrow, which is what
                  # the line says. The four-script corpus this list was measured on had no reversal line, so the
                  # word was simply absent; it is the same relation in wording the corpus lacked, not a new one.
                  "उल्ट",
                  # 2026-12-11 (main): the nominal and causative forms of the same four relations, so a line that
                  # states the relation with a noun or a causative still draws. Same relations, no new concept.
                  "बढाउ", "घटाउ", "वृद्धि", "ह्रास", "उकालो", "ओरालो", "गिरावट", "पतन", "फैलाव"),
    # 2026-12-11 (main): निर्धारण, तोक, लागू added for determination ("the rule determines your cost", "the
    # authority sets a rate", "applies to all"). Measured: 4 of 25 cards to 6 of 25. Note that "sets a rate,
    # applies to all" is an obligation rather than a mechanism, so if an arrow ever reads wrong on a card like
    # that, these three are the forms to pull first.
    "cause": ("किनभने", "कारण", "गर्दा", "हुनाले", "त्यसैले", "लेखा", "निर्धारण", "तोक", "लागू"),
}

# 2026-12-12 (main, pk: a reel of cards is not the level he wants): the LAYERING relation - one thing under
# another - which is what "बाक्लो बादलमुनि ज्वालामुखी छन्" (under the thick clouds there are volcanoes) states.
# Nepali marks this relation with a POSTPOSITION that is written onto the end of the noun, so these are matched at
# the END of a word, not the start: "बादलमुनि" ends in मुनि, and a word-start match would never see it. This is the
# one place a suffix match is correct, and it is why it is a separate list rather than a widened stem list.
# Kept tight on purpose: "तल" (down/below) is left out because the closing call-to-action says "तल कमेन्ट
# गर्नुहोस्" (comment below), and a band drawn on the CTA card would be a lie about the line.
SUFFIX_TRIGGERS: dict[str, tuple[str, ...]] = {
    "layering": ("मुनि", "भित्र", "भितर"),
}

# Parked primitives: the triggers stay (so the log can say why a card drew nothing), but nothing selects them.
# main 2026-12-11: at phone size the two masses read as an equals sign, which is a misread rather than a taste
# problem. It comes back only when a real line's wording forces a containment or closure drawing, designed for
# that line instead of in the abstract.
PARKED = {
    "gate": "parked 2026-12-11: two masses read as an equals sign at phone size",
}

# A hedged claim never gets a drawn mechanism: the drawing would assert what the sentence does not.
HEDGES = ("भनिन्छ", "भनिएको", "हुनसक्छ", "संदिग्ध", "सम्भवतः", "आरोप", "जस्तो देखिन्छ", "मानिन्छ")

# Which card kinds may carry a primitive at all. A hook is type-only by rule (main 2026-12-11).
ALLOWED_KINDS = ("body", "close")
MAX_PER_REEL = 2

_PUNCT = "।॥,;:!?()[]\"'“”‘’…—-–/"


def words(text: str) -> list[str]:
    return [w.strip(_PUNCT) for w in (text or "").split() if w.strip(_PUNCT)]


def hits_stem(text: str, stem: str) -> bool:
    """A stem has to START a word. See the module docstring for the two lines that proved it."""
    return any(w.startswith(stem) for w in words(text))


def hits_suffix(text: str, suffix: str) -> bool:
    """Whether any word in the line ENDS with this postposition. Nepali writes the postposition onto the noun."""
    return any(w.endswith(suffix) for w in re.findall(r"[\u0900-\u097F]+", text or ""))


def triggers_in(text: str) -> list[str]:
    """Primitives whose trigger list the line hits, in the spec's priority order. Parked ones included."""
    hits = []
    for name, stems in TRIGGERS.items():
        if any(hits_stem(text, stem) for stem in stems):
            hits.append(name)
    for name, suffixes in SUFFIX_TRIGGERS.items():
        if any(hits_suffix(text, suf) for suf in suffixes):
            hits.append(name)
    return hits


def is_hedged(text: str) -> bool:
    return any(h in (text or "") for h in HEDGES)


def select(card: dict, prev_primitive: str | None = None, used: dict[str, int] | None = None,
           kind: str = "body") -> tuple[str | None, str]:
    """The primitive this card may draw, or (None, reason) with the rule that refused it.

    Order is the spec's: R1 trigger, R2 hedge, R3 the card already has a visual, R4 same as the previous card and
    the per-reel cap.
    """
    text = card.get("title") or ""
    used = used or {}
    if kind not in ALLOWED_KINDS:
        return None, "R0 kind: only a body or close card may carry a primitive"
    hits = triggers_in(text)
    if not hits:
        return None, "R1 no trigger word for any primitive"
    if is_hedged(text):
        return None, "R2 hedged claim"
    if card.get("stock_video") or card.get("fact_graphic") or card.get("art"):
        return None, "R3 the card already carries a visual"
    live = [name for name in hits if name not in PARKED]
    if not live:
        return None, "R5 parked: %s" % "; ".join("%s (%s)" % (n, PARKED[n]) for n in hits)
    for name in live:
        if prev_primitive == name:
            continue
        if used.get(name, 0) >= MAX_PER_REEL:
            continue
        return name, "ok"
    if prev_primitive and set(live) == {prev_primitive}:
        return None, "R4 same primitive as the previous card"
    return None, "R4 per-reel cap reached"
