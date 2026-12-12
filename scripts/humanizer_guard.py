"""What the humanizer may not do: rewrite a frozen line, or take a script below its band.

main 2026-12-12: "the humanizer may not rewrite a frozen line and may not take a script below the band."
Run 48944258793 measured it: the writer produced the frozen sign-off correctly (8 lines, 62 words) and the
humanizer rewrote the close into a different question and trimmed the hook and one body line, leaving 59
words. The pre-voice gate would have refused the close ("the close is not the frozen sign-off"); the
validator refused the length first. Neither rule moves here: the frozen text is the frozen text, and the
band is the band. Only the stage that was breaking them is held to them.
"""
from __future__ import annotations

import frozen_lines_ne as fz
import length_reask as lr
import word_band as wb


def restore_frozen(before, after):
    """Put the frozen Nepali text back on any line the humanizer rewrote. Returns the line numbers restored."""
    restored = []
    for a, b in zip(before or [], after or []):
        text = (a.get('text') or '')
        if fz.is_frozen_ne(text) and (b.get('text') or '') != text:
            b['text'] = text
            restored.append(b.get('n'))
    return restored


def below_band(before, after, lang='ne'):
    """A humanizer error string when the humanizer moved the script further below the band, else None.

    Only fires when the humanizer made it worse: a draft the writer already handed over short is the length
    ask's job, not the humanizer's, and the humanizer cannot invent words to fill it.
    """
    was, now = lr.count(before), lr.count(after)
    lo, hi = wb.band(lang)
    if now < lo and now < was:
        return 'Humanizer took the script below the band: %d words, the band is %d to %d' % (now, lo, hi)
    return None
