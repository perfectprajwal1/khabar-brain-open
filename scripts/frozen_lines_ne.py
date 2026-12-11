"""The frozen Nepali fixed lines (pk via main 2026-12-11).

These are the same words on every reel, so they must never be translated again: a rewrite drifts them
(GLK's Nepali for the re-hook came back as "and that is the strange part", the wrong line). The map is
keyed by the English string the writer and the composer emit, not by line number, because a fixed line
lands at a different position on every reel and assets/voice/approved_lines.json freezes by position
inside one approved script.

pk dropped "That detail is worth a pause.": it repeated the picture-that line in other words and has no
short Nepali equivalent, so it is out of the library and is never emitted.

One source of truth for the values: fact_composer.FIXED_LIBRARY and viral_rules.REHOOK / SIGNOFF are the
English side, and tests/test_frozen_lines_ne.py fails if the two sides drift apart.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))

import viral_rules

REHOOK_EN = viral_rules.REHOOK
SIGNOFF_EN = viral_rules.SIGNOFF

FROZEN = {
    REHOOK_EN: 'तर कथा यहीँ सकिँदैन।',
    'And that is the strange part.': 'अनि यही त अनौठो कुरा हो।',
    'It does not stop there.': 'अझै बाँकी छ।',
    'Picture that for a moment.': 'एक छिन त्यो सोच्नुहोस्।',
    'And there is more.': 'अनि अरु पनि छ।',
    SIGNOFF_EN: 'अर्को के बुझाउने? तल कमेन्ट गर्नुहोस्।',
}

SIGNOFF_NE = FROZEN[SIGNOFF_EN]
NE_VALUES = tuple(FROZEN.values())


def norm(text):
    """One spelling for lookups: collapsed spaces and a straight apostrophe, so a typographic one still matches."""
    return ' '.join(str(text or '').replace('\u2019', "'").split())


_BY_NORM = {norm(k): v for k, v in FROZEN.items()}


def frozen_ne(english):
    """The frozen Nepali for an English fixed line, or None when the line is not one of them."""
    return _BY_NORM.get(norm(english))


def is_frozen_ne(text):
    return norm(text) in {norm(v) for v in NE_VALUES}


def apply(en_lines, ne_lines):
    """Put the frozen Nepali on the lines whose ENGLISH source is a frozen line.

    Keyed by the English text, so a fixed line lands correctly wherever the composer put it. Returns
    (lines, frozen ns): the caller records which lines it froze so the repair pass leaves them alone.
    """
    if len(en_lines) != len(ne_lines):
        # zip would silently drop the tail, which would ship a reel missing its facts. Fail closed instead.
        raise ValueError('frozen-line substitution needs one Nepali line per English line, got %d and %d'
                         % (len(en_lines), len(ne_lines)))
    out, frozen = [], []
    for en, ne in zip(en_lines, ne_lines):
        value = frozen_ne(en.get('text'))
        line = dict(ne)
        if value is not None:
            line['text'] = value
            frozen.append(line.get('n'))
        out.append(line)
    return out, frozen
