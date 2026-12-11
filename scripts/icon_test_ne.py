"""The icon test: an icon may appear only when every check passes.

pk 2026-12-11 via main (GLM visual review), item 5. On the Nepali path the English alias table never matched, so
almost every card ended up with no icon; the fix is not a looser match but a frozen Nepali token set with a real
test in front of it. An icon is placed only when ALL of these hold:

1. the card's own narration contains a frozen Nepali token for one concept;
2. the anchor is a spoken word of that card, and that word is not already in the headline (an icon that repeats
   the words above it is decoration);
3. no other card in the same reel already carries that concept;
4. the concept is not the one used in recent reels (assets/facts/used_history.json).

Any failure means no icon, and the reason is recorded. A wrong token fails safe: no match, no icon.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Frozen: changing these changes what every future reel shows, so they are pinned by tests.
FROZEN_NE: dict[str, tuple[str, ...]] = {
    "ua-droplet": ("पानी", "आँसु", "थोपा"),
    "ua-heart": ("मुटु", "हृदय", "धड्कन"),
    "ua-clock": ("समय", "घडी", "मिनेट", "सेकेन्ड"),
    "ua-sun": ("सूर्य", "घाम", "सूर्यको"),
    "ua-moon": ("चन्द्रमा", "जून"),
    "ua-star": ("तारा", "ताराहरू"),
    "ua-globe": ("पृथ्वी", "संसार", "धर्ती"),
    "ua-cloud-lightning": ("बिजुली", "चट्याङ", "आँधी"),
    "ua-wind": ("हावा", "ग्यास"),
    "ua-cloud-snow": ("हिउँ", "बरफ", "चिसो"),
    "ua-thermometer": ("तापक्रम", "तातो", "गर्मी"),
    "ua-visibility": ("आँखा", "आँखाहरू", "दृष्टि"),
    "ua-shield": ("सुरक्षा", "जोगाउने", "बचाउने"),
    "ua-zap": ("ऊर्जा", "शक्ति"),
}
_WORD = re.compile(r"[\u0900-\u097F]+")


def words(text: str) -> list[str]:
    """Nepali word tokens, in order, without punctuation."""
    return _WORD.findall(text or "")


def headline_words(scene: dict) -> set[str]:
    return set(words(scene.get("title", "")))


def match_concept(text: str) -> tuple[str, str] | None:
    """First (concept, token) whose frozen token appears in the text, else None."""
    toks = words(text)
    for concept, frozen in FROZEN_NE.items():
        for t in frozen:
            if t in toks:
                return concept, t
    return None


def recent_concepts(root: Path = ROOT, limit: int = 3) -> set[str]:
    """Concepts used by the last few reels, if the history file records them."""
    p = root / "assets/facts/used_history.json"
    if not p.exists():
        return set()
    try:
        data = json.loads(p.read_text())
    except Exception:
        return set()
    seq = data.get("recent_icons") or []
    if isinstance(data.get("last_icon"), str):
        seq = list(seq) + [data["last_icon"]]
    return set(seq[-limit:])


def choose(scene: dict, taken: set[str], recent: set[str]) -> tuple[str, str, str] | tuple[None, None, str]:
    """(concept, anchor_word, 'ok') or (None, None, reason). Any fail means no icon."""
    narration = scene.get("narration") or scene.get("title") or ""
    hit = match_concept(narration)
    if not hit:
        return None, None, "no frozen Nepali token in this card"
    concept, token = hit
    if token in headline_words(scene):
        return None, None, "anchor word is already in the headline"
    if concept in taken:
        return None, None, "concept already used by another card in this reel"
    if concept in recent:
        return None, None, "concept used in a recent reel"
    return concept, token, "ok"
