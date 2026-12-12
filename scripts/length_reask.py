"""One second ask when the only thing wrong with a draft is its length.

main 2026-12-12: "the writer gets told the number it is measured against and one second ask when length is the only
failure, which is what the English path already does". The English path re-asks inside the writer's own repair loop; on
the Nepali news path the word-band failure is downgraded to advisory in preview mode, so the loop never sees it and the
draft is refused later by the validator with no chance to fix it. Measured, four runs of the same pack: five lines and
39 words, then 6/53, then 6/62, then 6/61 - every other gate green.

Bounded by construction: one extra ask, no third, and the band itself never moves.
"""
from __future__ import annotations

import word_band as wb


def count(lines) -> int:
    """The same count the validator uses: spoken words across every line."""
    return sum(len((l.get('text') or '').split()) for l in lines or [])


def needed(lines, lang='ne') -> bool:
    """True when the draft is outside the band for its language."""
    return bool(lines) and not wb.in_band(count(lines), lang)


def ask_text(prompt, lines, lang='ne') -> str:
    """The second ask: the same prompt, the measured count, and the band it has to land in."""
    lo, hi = wb.band(lang)
    return (prompt.rstrip() + '\n\nLENGTH FIX: your draft was %d spoken words and the band for this reel is %d to %d. '
            'Rewrite the whole script inside that band, at %d words. Keep the same propositions and the same claim ids, '
            'and extend the body lines with material the ledger already states - never add a fact it does not. This is '
            'the only reason the draft was refused.' % (count(lines), lo, hi, hi - 3))


def lines_from(answer):
    """The lines in a model answer, whether it wrapped them or returned the bare array (run 48941511200: the ask
    returned a list and the caller called .get on it)."""
    if isinstance(answer, list):
        return answer or None
    if isinstance(answer, dict):
        got = answer.get('lines')
        return got if isinstance(got, list) and got else None
    return None


def carry_metadata(old, new):
    """Keep the metadata of the line each new line replaces.

    The ask returns wording only. Run 48945005564: the extended lines replaced the old ones wholesale and the
    next stage died on KeyError('emotion'). The ask is told to keep every claim id and the order, so the
    metadata comes from the line it replaces, never from the model.
    """
    for o, n in zip(old or [], new or []):
        n['n'] = o['n']
        n['emotion'] = o['emotion']
        n['role'] = o.get('role', '')
        n['claims'] = o.get('claims', [])
    return new
