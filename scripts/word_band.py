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


def band(lang: str = "en") -> tuple[int, int]:
    """The accepted word range for a language. Unknown languages get English, never a wider band."""
    return BANDS.get((lang or "en").lower(), BANDS["en"])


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
