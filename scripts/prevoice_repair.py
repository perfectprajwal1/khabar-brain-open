"""One bounded repair of the lines a pre-voice gate refused.

main 2026-12-12: "Feed the blocking reasons back into the writer the way the existing retry loop does, bounded, and if
the second attempt still fails then it fails closed as it does now."

This is the second attempt and nothing more. It rewrites only the lines named in the reasons, keeps every other line
byte for byte, and carries the metadata (line number, claim ids, emotion, role) from the line it replaces rather than
taking it from the model. The gates themselves do not move: whatever comes back faces the same checks, and if it still
fails the run stops exactly where it stopped before.
"""
from __future__ import annotations

import json
import re


def offending_lines(problems, lines):
    """The line numbers named in the gate reasons, in order, restricted to lines that exist."""
    known = {int(l.get('n')) for l in lines or [] if str(l.get('n')).isdigit()}
    out = []
    for p in problems or []:
        # the gates name the line as "line 3: ...", sometimes after a stage prefix ("nepali: line 3: ...")
        for m in re.finditer(r'\bline (\d+)\b', str(p)):
            n = int(m.group(1))
            if n in known and n not in out:
                out.append(n)
    return out


def prompt(lines, problems):
    """The ask: the same script, only the refused lines rewritten, the rules that failed stated plainly."""
    bad = offending_lines(problems, lines) or [l.get('n') for l in lines or []]
    keep = [l for l in lines or [] if l.get('n') not in bad]
    return ('The script below failed these checks. Rewrite ONLY the lines they name and reply with the whole script, '
            'same number of lines, same order, same claim ids, same emotion and role fields.\n'
            'Rules you must satisfy:\n- ' + '\n- '.join(str(p) for p in problems or []) +
            '\nDo not change any other line, do not add a fact, do not drop a claim id.\n'
            'Lines to fix: ' + ', '.join(str(n) for n in bad) + '\n'
            'Lines that must stay exactly as they are: ' + json.dumps(
                [{'n': l['n'], 'text': l['text']} for l in keep], ensure_ascii=False) + '\n'
            'Full script: ' + json.dumps([{'n': l['n'], 'text': l['text'], 'claims': l.get('claims', []),
                                           'emotion': l.get('emotion'), 'role': l.get('role', '')}
                                          for l in lines or []], ensure_ascii=False))


_DIGITS = re.compile(r'\d+(?:[.,]\d+)*')
# A word is a whitespace-separated token with edge punctuation stripped. A regex over 'letters' is wrong here: the
# virama and the other combining marks are not word characters, so 'सुन्दर' would split into 'सुन' + 'दर'.
_EDGE = ' \t\n\r.,;:!?()[]{}\"\'“”‘’—–-/…।॥'


def _words(text):
    out = []
    for raw in (text or '').split():
        w = raw.strip(_EDGE)
        if w:
            out.append(w)
    return out


def apply(lines, answer, may_change=None):
    """The repaired lines with metadata carried over, or (None, why) when the answer cannot be trusted.

    2026-12-12 (audit): this used to take the model's text for EVERY line, so a repair could rewrite lines no gate had
    refused. Only the lines named in the reasons may change now; any other line that differs is a rejected repair. A
    repair may also never introduce or alter a number: every figure it says must already be in the line it replaced.
    (Dropping one is allowed, so a shortened hook is still a legitimate repair; a new figure never is.) The Nepali
    traceability check runs again on whatever comes back, in prevoice_gates.
    """
    if isinstance(answer, dict):
        answer = answer.get('lines')
    if not isinstance(answer, list) or not answer:
        return None, 'the repair returned no lines'
    if len(answer) != len(lines or []):
        return None, 'the repair changed the line count (%d for %d)' % (len(answer), len(lines or []))
    # shape first (count, empty lines), then content: a malformed answer is reported as malformed, not as a content
    # violation on whichever line happened to be checked first
    for old, new in zip(lines, answer):
        text = (new.get('text') or '').strip() if isinstance(new, dict) else ''
        if not text:
            return None, 'the repair returned an empty line at %s' % old.get('n')
    allowed = set(may_change) if may_change is not None else None
    # 2026-12-12 (audit): the re-run gates compare the Nepali against the PRE-repair English, so a repair could slip in a
    # phrase nothing supports. This is the code-level check for that, with no model call: a repaired line may only use
    # words the script already used (any line, frozen lines included), and it keeps the claim ids it was written with.
    vocab = set()
    for l in lines or []:
        vocab |= set(_words(l.get('text') or ''))
    out = []
    for old, new in zip(lines, answer):
        text = (new.get('text') or '').strip() if isinstance(new, dict) else ''
        if not text:
            return None, 'the repair returned an empty line at %s' % old.get('n')
        if allowed is not None and old.get('n') not in allowed and text != (old.get('text') or '').strip():
            return None, 'the repair changed line %s, which no gate refused' % old.get('n')
        # traceability: a repair may not introduce or alter a number. Every figure it says must already be in the line
        # it replaced. (It may drop one; a shortened hook is a legitimate repair, a new figure never is.)
        _before = set(_DIGITS.findall(old.get('text') or ''))
        _new = [d for d in _DIGITS.findall(text) if d not in _before]
        if _new:
            return None, 'the repair added a number to line %s: %s' % (old.get('n'), ', '.join(_new))
        _newwords = [w for w in _words(text) if w not in vocab]
        if _newwords:
            return None, ('the repair introduced words the script never used on line %s: %s'
                          % (old.get('n'), ', '.join(_newwords[:6])))
        fixed = dict(old)
        fixed['text'] = text
        out.append(fixed)
    return out, ''
