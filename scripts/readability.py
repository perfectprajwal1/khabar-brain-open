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


_AUX = {'is', 'are', 'was', 'were'}
_Q_BAD = {'the', 'a', 'an', 'their', 'its', 'his', 'her', 'your', 'our', 'they', 'we', 'you', 'it', 'he', 'she',
          'this', 'that', 'these', 'those', 'from', 'with', 'by', 'to', 'at', 'on', 'into', 'about', 'when', 'while',
          'because', 'but', 'and', 'or', 'than', 'as', 'have', 'has', 'had', 'will', 'would', 'could', 'should',
          'can', 'does', 'do', 'did', 'get', 'gets', 'make', 'makes', 'use', 'uses', 'allow', 'allows', 'cause',
          'causes', 'come', 'comes', 'take', 'takes', 'give', 'gives', 'form', 'forms', 'turn', 'turns', 'grow',
          'grows', 'live', 'lives', 'eat', 'eats', 'kill', 'kills', 'maim', 'help', 'helps', 'need', 'needs',
          'become', 'becomes', 'produce', 'produces', 'contain', 'contains', 'carry', 'carries', 'hold', 'holds',
          'move', 'moves', 'work', 'works', 'mimic', 'mimics', 'survive', 'survives', 'rotate', 'rotates'}


def hook_errors(text):
    """Fail-closed grammar check for a template question hook (pk 2026-12-09 via main). Hooks such as
    'What is prey allowing the ant for?' or 'What is Flamingos get their pink for?' are built from
    claim fragments and are not real questions. Rule: a 'What/Which is/are ...' hook may only hold a
    plain noun phrase after the auxiliary: no determiner mid-phrase, pronoun, preposition, clause
    glue, verb form or -ing/-ed word. A bad hook is not repaired; the composer's statement hook is
    the fallback. Statement hooks and other shapes are not touched. Returns a list of errors (empty = fine)."""
    t = (text or '').strip()
    if not t.endswith('?'):
        return []
    words = [w.strip('.,;:!?"\'()') for w in t.split()]
    words = [w for w in words if w]
    if len(words) < 3 or words[0].lower() not in ('what', 'which'):
        return []
    if words[0].lower() == 'what':
        if words[1].lower() not in _AUX:
            return []
        body = words[2:]
    else:
        # 'Which {noun} {aux} {participle}?'
        if len(words) != 4 or words[2].lower() not in _AUX:
            return []
        body = [words[1], words[3]]
    if body and body[-1].lower() == 'for':
        # dangling preposition: 'What is internal mechanism for?' is not a real question
        return ['hook is not a real question (dangling preposition): %r' % t[:60]]
    if words[0].lower() == 'what' and words[1].lower() in ('is', 'was') and len(body) >= 2:
        # bare singular multi-word noun phrase with no determiner ('What is internal mechanism?')
        return ['hook is not a real question (singular noun phrase with no determiner): %r' % t[:60]]
    bad = [w for w in body if w.lower() in _Q_BAD or (w.lower().endswith('ing') and len(w) > 4)
           or (words[0].lower() == 'what' and w.lower().endswith('ed') and len(w) > 4)]
    if bad:
        return ['hook is not a real question (template fragment: %s): %r' % (', '.join(bad), t[:60])]
    return []


def _spoken_tokens(text):
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)?", str(text or '').lower())


_HOOK_REPEAT_MIN_TOKENS = 4


def hook_repeat_errors(lines, min_tokens=_HOOK_REPEAT_MIN_TOKENS):
    """Fail-closed: the hook phrase is never spoken a second time verbatim (pk 2026-12-10 via main).

    Run 48417566900 (wood frog, 2026-12-10) died AFTER the voice was already made:
      line 1 'Wood frogs utilize a cryogenic freezing process.'
      line 2 'Now, Wood frogs utilize a cryogenic freezing process during hibernation.'
    engine/auto_typography needs exactly ONE exact aligned-word match to pop the opening word by
    word; the restatement made it two, the opening typography was dropped, and
    new_story_top_prepare.py hard-fails there when the preview fallback is off. Repeating the hook
    is filler too: the first seconds of the reel say nothing new. The deterministic composer
    already refuses such a candidate (its own uniqueness check); this one makes the writer and
    humanizer stages repair it while calls remain, and fails closed if it survives.
    """
    lines = list(lines or [])
    if len(lines) < 2:
        return []
    hook = _spoken_tokens(lines[0].get('text'))
    if len(hook) < min_tokens:
        return []   # a three-word opening repeated later is a phrase, not a restatement
    errs = []
    for l in lines[1:]:
        toks = _spoken_tokens(l.get('text'))
        if any(toks[i:i + len(hook)] == hook for i in range(len(toks) - len(hook) + 1)):
            errs.append('line %s: repeats the hook phrase verbatim (%r)'
                        % (l.get('n', '?'), str(l.get('text', ''))[:60]))
    return errs


def line_errors(lines, fixed_lines=None):
    """Returns ['line N: reason', ...] for spoken lines that are not whole sentences."""
    fixed = {str(f).strip().lower() for f in (fixed_lines or [])}
    errs = []
    prev = None
    for l in (lines or [])[:1]:
        errs += ['line %s: %s' % (l.get('n', 1), e) for e in hook_errors(str(l.get('text', '') or ''))]
    for l in lines or []:
        n = l.get('n', '?')
        text = str(l.get('text', '') or '').strip()
        if not text:
            errs.append('line %s: empty spoken line' % n)
            continue
        if '=' in text:
            errs.append('line %s: contains markup (%r)' % (n, text[:60]))
        first = text.lstrip(_OPENERS)[:1]
        # 2026-12-12: the rule is "a line must not start lowercase", and it can only be asked of a script that HAS
        # case. Devanagari has none: 'ग'.isupper() is False, so every Nepali line was reported as "starts mid-thought"
        # - five of the eight errors the writer's M02 gate raised on the first news reel that reached it (run
        # 48934450301). Same class of defect as the M01 stem and the Devanagari evidence gate: the check could not read
        # the language. A character that is neither upper nor lower has no case, so the rule does not apply to it; the
        # rule for Latin is untouched.
        if first and first.isalpha() and first.islower() and not first.isupper():
            errs.append('line %s: starts mid-thought (lowercase %r)' % (n, text[:40]))
        core = _core(text)
        if core and core[-1] not in _TERMINAL and text.lower() not in fixed:
            errs.append('line %s: does not end a thought (no end punctuation): %r' % (n, text[:50]))
        if text.lower().strip(' .,!?') in _GLUE and prev is not None and _core(prev)[-1:] not in tuple(_TERMINAL):
            errs.append('line %s: glue line inside a sentence (%r)' % (n, text[:40]))
        prev = text
    errs += hook_repeat_errors(lines)
    return errs
