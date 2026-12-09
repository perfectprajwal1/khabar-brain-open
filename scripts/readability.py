"""Readability gate (pk 2026-12-09 via main: "every spoken line must be a whole sentence").

Run 48266617582 (Io) passed every truth gate and still shipped an unlistenable script:
  "==== Volcanism ==== The tidal heating produced?"     (markup + fragment hook)
  "Turns out, The tidal heating produced"               (sentence cut, no end punctuation)
  "by Io's forced orbital eccentricity has made it ..." (starts mid-thought, lowercase)
  "Picture that for a moment."                          (glue inside a sentence)
Truth checks cannot see this: the words were all quoted. This gate judges the SHAPE of a
spoken line, and it fails closed - a broken script is rejected instead of posted.

Rules (a line must satisfy all):
  1. no markup: no '=' run in the text
  2. starts a thought: first visible character is an uppercase letter, a digit, or an
     opening quote/bracket - never a lowercase word
  3. ends a thought: last visible character is terminal punctuation (. ! ? … : ; or a
     closing quote/bracket after one)
Glue/filler lines inside a sentence are caught by 2 and 3 together: a filler line follows a
line that does not end a thought, and the fragment that follows starts lowercase.
"""
import re

_TERMINAL = '.!?…:;'
_CLOSERS = '"\'”’)]}»'
_OPENERS = '"\'“‘([{«'
_GLUE = {'picture that for a moment', 'but that\'s not the full story', 'here\'s the thing',
         'think about that', 'let that sink in', 'wait for it', 'and here\'s why'}


def _core(text):
    t = (text or '').strip()
    while t and t[-1] in _CLOSERS:
        t = t[:-1].rstrip()
    return t


def line_errors(lines, fixed_lines=None):
    """Returns ['line N: reason', ...] for spoken lines that are not whole sentences."""
    fixed = {str(f).strip().lower() for f in (fixed_lines or [])}
    errs = []
    prev = None
    for l in lines or []:
        n = l.get('n', '?')
        text = str(l.get('text', '') or '').strip()
        if not text:
            errs.append('line %s: empty spoken line' % n)
            continue
        if '=' in text:
            errs.append('line %s: contains markup (%r)' % (n, text[:60]))
        first = text.lstrip(_OPENERS)[:1]
        if first and first.isalpha() and not first.isupper():
            errs.append('line %s: starts mid-thought (lowercase %r)' % (n, text[:40]))
        core = _core(text)
        if core and core[-1] not in _TERMINAL and text.lower() not in fixed:
            errs.append('line %s: does not end a thought (no end punctuation): %r' % (n, text[:50]))
        if text.lower().strip(' .,!?') in _GLUE and prev is not None and _core(prev)[-1:] not in tuple(_TERMINAL):
            errs.append('line %s: glue line inside a sentence (%r)' % (n, text[:40]))
        prev = text
    return errs
