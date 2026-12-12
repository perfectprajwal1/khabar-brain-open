"""The Nepali words that actually ship: the last checks before the voice, and they block.

main 2026-12-12, after a content audit: the spoken-register rules in talking_pass_ne were wired into the news path as
ADVISORY only (prevoice_gates.run recorded them and let the reel through), so a shipped script could carry an indirect
question, a one-word fragment like "अनि।", a truncated loanword like "ट्रयाप-ज", or a close that was not the frozen
Nepali sign-off. The register list itself was real and already ran; what was missing was the block.

This module holds the checks that were missing, as pure functions so they can be tested without a build:
  fragments   a one-word sentence ("अनि।") is not a spoken line
  joiners     a hyphen joining a single letter ("ट्रयाप-ज") is a broken word, not a word
  frozen      the frozen lines (sign-off, re-hook and the other fixed lines) are the same words on every reel; a close
              spelling or a near-miss is a rewrite, and a rewrite is exactly what freezing exists to stop
Everything here fails closed: a hit is a reason not to ship.
"""
from __future__ import annotations

import re

_DEV = re.compile('[\u0900-\u097F]')


def is_nepali(text):
    return bool(_DEV.search(text or ''))


def sentences(text):
    """The sentences in a line, split on the Devanagari danda and Western terminators."""
    return [s.strip() for s in re.split(r'[।.!?]+', text or '') if s.strip()]


def fragments(lines):
    """Line numbers with a one-word sentence. A spoken line is a phrase, never a single word and a full stop."""
    out = []
    for l in lines or []:
        text = (l.get('text') or '').strip()
        if not is_nepali(text):
            continue
        for s in sentences(text):
            if len(s.split()) == 1:
                out.append({'n': l.get('n'), 'why': 'one-word sentence %r is not a spoken line' % s})
                break
    return out


_HYPHEN = re.compile(r'(?<=\S)[-\u2010-\u2015](?=\S)')


def broken_joiners(lines):
    """Line numbers with a hyphen joining a single letter: a truncated loanword, not a word."""
    out = []
    for l in lines or []:
        text = (l.get('text') or '')
        if not is_nepali(text):
            continue
        for m in _HYPHEN.finditer(text):
            left = text[:m.start()].split()[-1] if text[:m.start()].split() else ''
            right = text[m.end():].split()[0] if text[m.end():].split() else ''
            if len(left) <= 1 or len(right) <= 1:
                out.append({'n': l.get('n'),
                            'why': 'hyphen joins a one-letter part (%r-%r): a truncated word never reaches the voice'
                                   % (left, right)})
                break
    return out


def _frozen_values():
    """The frozen Nepali values and the sign-off.

    frozen_lines_ne defines FROZEN (English fixed line -> Nepali), NE_VALUES and SIGNOFF_NE. There is no separate
    REHOOK_NE constant, so the re-hook is covered as one of the frozen values rather than by a name of its own.
    """
    # 2026-12-12 (audit): this used to swallow an import error and return nothing, which silently switched off the
    # frozen-line checks - the exact failure the checks exist to prevent. A missing module is now a problem, not a pass.
    import frozen_lines_ne
    return list(frozen_lines_ne.NE_VALUES), frozen_lines_ne.SIGNOFF_NE


def frozen_rewrites(lines):
    """A frozen line written almost, but not exactly, as frozen.

    A line that opens with the same first word as a frozen line and shares most of its words is a rewrite of a line
    that must never be rewritten. The exact frozen text is fine; anything close to it is not.
    """
    values, _signoff = _frozen_values()
    if not values:
        return []
    out = []
    for l in lines or []:
        text = ' '.join((l.get('text') or '').split())
        if not text:
            continue
        for frozen in values:
            f = ' '.join(frozen.split())
            if text == f:
                continue
            fw, tw = f.split(), text.split()
            if not fw or not tw or fw[0] != tw[0]:
                continue
            shared = len(set(fw) & set(tw))
            if shared >= max(2, int(0.6 * len(fw))):
                out.append({'n': l.get('n'), 'why': 'near-miss of a frozen line %r: frozen lines ship word for word'
                                                      % f[:40]})
                break
    return out


def signoff(lines):
    """The close must be the frozen Nepali sign-off, exactly, when frozen_lines_ne defines one."""
    values, signoff_ne = _frozen_values()
    if not signoff_ne or not lines:
        return []
    last = ' '.join((lines[-1].get('text') or '').split())
    if not is_nepali(last):
        return []
    if last != ' '.join(signoff_ne.split()):
        return [{'n': lines[-1].get('n'), 'why': 'the close is not the frozen Nepali sign-off %r' % signoff_ne}]
    return []


def problems(lines):
    """Every reason the final Nepali lines may not ship. Empty list means they may.

    If the frozen-line module cannot be read at all, that is itself a reason: the reel cannot prove its fixed lines are
    the frozen ones, so it does not ship.
    """
    try:
        checks = fragments(lines) + broken_joiners(lines) + frozen_rewrites(lines) + signoff(lines)
    except Exception as exc:
        return ['the frozen-line check could not run: %r' % (exc,)]
    return ['line %s: %s' % (hit['n'], hit['why']) for hit in checks]
