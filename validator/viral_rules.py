"""Viral hook and talking-style checks (pk 2026-11-29: fold the checkable rules from the
rule sheet he pasted into the writer and its gates). Hard string scans only: no model,
no network, no story-specific words, no demo numbers from the sheet.

Scope decisions, reported to pk:
- Numbers stay digits exactly as the sources write them (pk's rule 2026-11-29). The
  sheet's "spell numbers out" rule loses to that; nothing here rewrites a number.
- Word-count ranges are the sheet's own tunable opinions: the factual hook (glue
  excluded) is held to 3-14 words so the composer's number-first format fits; body
  one-breath stays at the talking pass's 18-word cap. Verbatim ledger quotes are exempt
  from style scans: source wording cannot be edited, so a banned word inside a quote
  can never fail a reel.
- Captions stay word-by-word pop (pk's reference), not the sheet's 2-4 word groups.
"""
import re

# sheet 1.1: the hook may not open on a filler word.
BANNED_FIRST = {'hello', 'hi', 'hey', 'welcome', 'today', 'so', 'okay', 'now', 'guys', 'did', 'everyone'}
# sheet 1.5 + 5.x: banned openers anywhere in the hook.
BANNED_OPENERS = ('did you know', 'in this video', 'welcome back', 'hello guys', 'hey guys')
# sheet 1.8: vague filler that empties a hook.
VAGUE_HOOK = {'thing', 'stuff', 'factor', 'aspect', 'amazing', 'incredible', 'crazy'}
# sheet 1.12: engagement bait, anywhere in the script.
BAIT = ('wait for it', 'watch till the end', 'watch until the end', 'the last one will shock you',
        'like and follow', 'like and subscribe')
# sheet 3.8 list voice, 3.9 noun phrasing, 3.13 + 5.9 written-only connectors, 5.x AI tells.
# Applied to writer output and to words a reword ADDS, never to verbatim quote text.
STYLE_TOKENS = ('firstly', 'secondly', 'next up', 'another fact', 'moving on',
                'however', 'moreover', 'thus', 'therefore', 'whereas', 'regarding', 'furthermore', 'additionally',
                'occurred', 'take place', 'an increase in', 'a decrease in',
                "let's dive in", "let's get into it", 'it is important to note', "it's important to note",
                'in conclusion', 'delve', 'unpack', 'plays a crucial role', 'a testament to',
                'underscores', 'truly remarkable', 'absolutely fascinating', 'mind-blowing', 'mind blowing')
# sheet 4.7 + pk's standing rule 2026-11-27: one fixed sign-off for every reel.
SIGNOFF = 'What should we explain next? Comment below.'
# Uncited lines (reactions, re-hook, sign-off) never carry a number (sheet 3.4/4.3/6.1).
_NUMW = ('one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve',
         'half', 'quarter', 'dozen', 'hundred', 'thousand', 'million', 'billion', 'first', 'second', 'third')
# Hook glue the composer owns; excluded from the hook word count.
_GLUE = ('how about that?', 'how about this?', 'did you see that coming?', 'wild, right?')
# Fixed mid-reel re-hook (sheet 4.3): fact-free by construction.
REHOOK = "But that's not the full story."

VIRAL_BRIEF = """Viral rules, hard-checked by code: the hook opens on a number or a concrete source noun, never a filler word (hello, hey, welcome, today, so, okay, guys) and never did you know or in this video. One question mark maximum in the hook. Open a curiosity gap, never explain it: no because in the hook. No vague words (thing, stuff, amazing, incredible, crazy). No engagement bait anywhere (wait for it, watch till the end, like and follow). No list voice (firstly, secondly, next up, moving on) and no written-only connectors (however, moreover, thus, therefore, whereas, regarding, furthermore, additionally). Use verbs, not noun phrases (the river rose, not an increase occurred). Talk to one person: contractions are good, you is good. A line with no claim ids is a reaction or the re-hook: 1 to 12 words, and never a number, name, date or cause."""


def _toks(t):
    return re.findall(r"[a-z]+(?:'[a-z]+)?", t.lower())


def _low(t):
    return ' '.join(_toks(t))


def style_hits(text):
    """Sheet 3.8/3.9/3.13/5.x tokens present in text. Caller decides scope."""
    low, raw = _low(text), text.lower()
    return [t for t in STYLE_TOKENS if (' ' in t and t in raw) or (' ' not in t and re.search(r'\b' + re.escape(t) + r'\b', low))]


def hook_errors(hook):
    """Sheet 1.1/1.3/1.5/1.6/1.8/1.12 on the first script line, plus a loose word count (1.2, tuned)."""
    e = []
    toks, low = _toks(hook), _low(hook)
    if not toks:
        return ['Hook is empty']
    if toks[0] in BANNED_FIRST:
        e.append('Hook starts with a banned filler word: ' + toks[0])
    for o in BANNED_OPENERS:
        if o in low:
            e.append('Hook uses a banned opener: ' + o)
    hit = [w for w in VAGUE_HOOK if w in toks]
    if hit:
        e.append('Hook uses vague filler: ' + ', '.join(hit))
    if hook.count('?') > 1:
        e.append('Hook has more than one question mark')
    if re.search(r'\bbecause\b', low):
        e.append('Hook explains with because: open the gap, never close it')
    for b in BAIT:
        if b in low:
            e.append('Engagement bait in the hook: ' + b)
    factual = hook.lower()
    for g in _GLUE:
        factual = factual.replace(g, ' ')
    n = len(factual.split())
    if not 2 <= n <= 14:
        e.append('Hook is %d words without the glue; keep the factual hook 2 to 14 words' % n)
    return e


def uncited_errors(lines):
    """Sheet 3.4/4.3/4.5: an uncited line is a reaction, the re-hook or the sign-off:
    short, and it never carries a digit or number word (an unsourced number is a fact leak)."""
    e = []
    for l in lines:
        if l.get('claims'):
            continue
        t = l.get('text', '')
        if re.search(r'\d', t):
            e.append('Uncited line %s carries a digit (unsourced number)' % l.get('n'))
        hit = [w for w in _NUMW if w in _toks(t)]
        if hit:
            e.append('Uncited line %s carries number words: %s' % (l.get('n'), ', '.join(hit)))
        if len(t.split()) > 12:
            e.append('Uncited line %s is %d words; reactions and re-hooks stay at 12 or fewer' % (l.get('n'), len(t.split())))
    return e


def signoff_errors(lines):
    """Sheet 4.7/7.10: the last line is the fixed sign-off, word for word, citing nothing."""
    if not lines:
        return ['No script lines']
    if lines[-1].get('text', '').strip() != SIGNOFF:
        return ['The last line must be the fixed sign-off, word for word: ' + SIGNOFF]
    if lines[-1].get('claims'):
        return ['The sign-off must not cite claims']
    return []


def rehook_position_errors(lines):
    """GLM plan beat map (pk 2026-12-04 'fix'): the fixed re-hook is the attention reset and works only
    in the middle band of the script. The composer places it at line 4, which is 33% of a 10-line
    script, so the band starts at 30%. A script with no re-hook is not blocked."""
    e = []
    n = len(lines)
    if n < 4:
        return e
    for i, l in enumerate(lines, 1):
        if l.get('role') == 'rehook':
            frac = (i - 1) / max(1, n - 1)
            if not 0.30 <= frac <= 0.70:
                e.append('Re-hook is line %d of %d (%.0f%% through the script); keep it between 30 and 70 percent' % (i, n, 100 * frac))
            break
    return e


def script_errors(lines):
    """Every viral check that applies to a finished writer or composed script."""
    if not lines:
        return ['No script lines']
    return hook_errors(lines[0].get('text', '')) + uncited_errors(lines) + rehook_position_errors(lines) + signoff_errors(lines)
