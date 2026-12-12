"""The spoken-script word band, defined once.

2026-12-11: one pipeline carried three different word counts. The writer prompt asked for 75 to 95 words, brain.py
aimed the Nepali draft at 76 to 80 with a comment calling the Nepali window 65 to 85, and the Nepali validator
refused at 65 to 85. Any of the three could fail a draft the other two would admit, and the run's failure log
could not tell you which one refused.

The numbers are not changed here. English stays 75 to 95 and Nepali stays 65 to 85, because that is what the
pipeline already enforced. What changes is that every stage reads them from this module, so there is one answer
per language. Migrating the call sites is deliberate and one at a time: spoken_contract (validator and prompt),
compact_story_prompts (writer prompt), brain (Nepali target), talking_pass, fact_composer, nepali_repair,
prevoice_gates, edge_glue.
"""
from __future__ import annotations

import os

BANDS: dict[str, tuple[int, int]] = {
    "en": (75, 95),
    "ne": (65, 85),
}

# The line window the writer prompt asks for, in the same place as the word band so a supply check and a prompt
# cannot disagree about how many lines the body has. The pre-voice validator allows a wider window (6 to 11);
# this is the floor the prompt aims at.
LINES: dict[str, tuple[int, int]] = {
    "en": (8, 10),
    "ne": (8, 10),
}


# 2026-12-12 (main, pk: raise the English floor to 78 for a Nepali reel): a Nepali rendering lands 11 to 12 words
# under its English draft on the production path (measured on venus-nasa-facts: 79 -> 67, 72 -> 61), because Nepali
# writes postpositions onto the noun and packs clauses the English spells out. So an English draft legally inside
# 75-95 could render under the Nepali floor of 65, and the reel died at the translation step through no fault of
# the translator. For a reel that will be voiced in Nepali the English floor moves to the Nepali floor plus that
# measured loss. The Nepali band itself does not move: pk's 65 to 85 is untouched.
POST_FLOOR: dict[str, int] = {"ne": 78}


def post_lang() -> str:
    """The language the verified lines will be voiced in, when it differs from the drafting language."""
    return (os.environ.get("KB_POST_LANG") or "").strip().lower()


def band(lang: str = "en") -> tuple[int, int]:
    """The accepted word range for a language. Unknown languages get English, never a wider band."""
    lo, hi = BANDS.get((lang or "en").lower(), BANDS["en"])
    if (lang or "en").lower() == "en" and post_lang() in POST_FLOOR:
        lo = max(lo, POST_FLOOR[post_lang()])
    return lo, hi


def line_floor(lang: str = "en") -> int:
    """The number of lines the writer is asked to fill at minimum."""
    return LINES.get((lang or "en").lower(), LINES["en"])[0]


def target(lang: str = "en") -> int:
    """The count the writer is asked to aim for: the middle of the band, rounded down."""
    lo, hi = band(lang)
    return (lo + hi) // 2


def in_band(count: int, lang: str = "en") -> bool:
    lo, hi = band(lang)
    return lo <= count <= hi


def draft_range(lang: str = "en", spread: int = 5) -> tuple[int, int]:
    """The range the writer is asked to aim for, a window inside the band rather than the whole of it."""
    t = target(lang)
    return (t - spread, t + spread)


def length_brief(lang: str = "en", draft: tuple[int, int] | None = None) -> str:
    """The length sentence as it appears inside a writer prompt, for either language."""
    lo, hi = band(lang)
    d0, d1 = draft or draft_range(lang)
    return "Draft%d-%d words, accepted range%d-%d words" % (d0, d1, lo, hi)


def message(count: int, lang: str = "en") -> str:
    """The one wording every stage uses when it refuses a draft for its length."""
    lo, hi = band(lang)
    return ("script must contain %d-%d words before voice (this draft has %d words; aim for about %d)"
            % (lo, hi, count, target(lang)))


def prompt_line(lang: str = "en", lines: tuple[int, int] = (8, 10)) -> str:
    """The same band as it appears inside a writer prompt."""
    lo, hi = band(lang)
    return "Use %d-%d lines, %d-%d words" % (lines[0], lines[1], lo, hi)


def news_length_brief(lang: str = "en") -> str:
    """The NEWS length sentence for the writer prompt, derived from the band the validator measures.

    Run 48938122029: "the body carries four propositions, write fewer fuller sentences" was read as fewer SHORT
    sentences, and the writer returned five lines and 39 words against a validator that wants 6 to 11 lines and 65 to
    85. The shape is a rule, so the prompt states it with the numbers the check uses.
    """
    lo, hi = band(lang)
    # Aim near the top, not the middle: the same lesson the English path already carries (KB_WORD_TARGET 82 in the
    # workflow, "78 was set for the Nepali ceiling and the writer undershot it by six every time"). Measured on this
    # path 2026-12-12: aim 75 gave 53 words, then 62 words, both under the 65 floor. A draft aimed at the top lands
    # inside the band.
    aim = hi - 3
    return ('NEWS LENGTH: EIGHT spoken lines - one hook, SIX body lines (one proposition each, the ledger carries eight '
            'so use six), one closing - and the whole script must be %d to %d spoken words in %s: aim for about %d. A '
            'body line is roughly 9 to 12 words. Measured 2026-12-12: drafts of five and six lines came back at 39, 53, '
            '61, 62 and 54 words and were refused for being short, while the ledger had the material for eight lines. '
            'Count the words before you answer; the run stops before the voice if the script is short.' % (lo, hi, lang, aim))
