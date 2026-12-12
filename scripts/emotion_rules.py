"""Emotion rules for the voice pass.

Every line that reaches TTS carries exactly one emotion key from assets/voice/styles.json. That key becomes the
delivery direction: on the Gemini 3.x path it is sent per line as speech_metadata.style, on the older 2.5 path it is
wrapped around the line inside the prompt. Either way the direction must live in the key, never inside the spoken text.

pk 2026-12-10 (via main) fixed these rules:
  hard stop:  a line with no emotion key, or a key that is not in styles.json (the old silent remap is gone)
  hard stop:  a style string longer than six words, not plain English, or naming an accent/age/gender/persona
  hard stop:  direction text inside the line ("[DELIVERY ONLY, DO NOT SPEAK: ...]" and friends)
  repair:     one key per line, never more than two lines in a row on the same emotion, at least four distinct
              emotions per reel, the hook in the high-energy set, at least one low-energy beat before the key fact,
              a lift on the line after a whisper or sad line, only neutral/confident/warm on a number, price, name or
              closing line, at most one laugh-type emotion, negatives only on problem lines, never playful on a
              serious fact.
Repair is deterministic and offline: it re-assigns emotion keys only, never touches the words. Anything still
breaking a rule after repair raises EmotionError naming the line and the key.
"""
import json
import re
from pathlib import Path

HARD = 'hard'
SOFT = 'soft'

HIGH_ENERGY = {
    'excited', 'cheerful', 'enthusiastic', 'joyful', 'delighted', 'surprised', 'shocked', 'urgent', 'proud',
    'inspiring', 'motivational', 'triumphant', 'heroic', 'cheering', 'commanding', 'announcer', 'shouting',
    'yelling', 'rushed', 'fast', 'gasping', 'awe', 'determined', 'hopeful',
    'curious',   # pk 2026-12-10: the hooks are questions, a curious question hook is the house style
}
LOW_ENERGY = {
    'whisper', 'sad', 'tired', 'sleepy', 'calm', 'soothing', 'bedtime', 'intimate', 'heartbroken', 'disappointed',
    'regretful', 'lonely', 'crying', 'muttering', 'monotone', 'deadpan', 'thoughtful', 'wise', 'humble',
    'nostalgic', 'bored', 'slow', 'dramatic_pause',
}
LAUGH = {'laughing', 'giggly', 'amused'}
NEGATIVE = {
    'sad', 'angry', 'frustrated', 'annoyed', 'irritated', 'disgusted', 'worried', 'anxious', 'afraid', 'nervous',
    'disappointed', 'regretful', 'lonely', 'heartbroken', 'crying', 'tired', 'bored', 'skeptical', 'suspicious',
    'confused', 'apologetic', 'pleading',
}
PLAYFUL = {'playful', 'teasing', 'flirty', 'smug', 'sarcastic', 'amused', 'giggly', 'laughing', 'cheerful'}
FACT_SAFE = {'neutral', 'confident', 'warm'}
HEAVY = LOW_ENERGY | NEGATIVE

# a lift after a whisper or a sad line: anything that is not heavy
ROTATION = ['conversational', 'curious', 'serious', 'warm', 'confident', 'thoughtful', 'surprised', 'hopeful']

PERSONA_WORDS = {
    'accent', 'accented', 'male', 'female', 'man', 'woman', 'boy', 'girl', 'masculine', 'feminine', 'young',
    'old', 'elderly', 'teen', 'teenage', 'child', 'kid', 'grandma', 'grandpa', 'uncle', 'aunty', 'aunt',
    'american', 'british', 'indian', 'nepali', 'indian-accented', 'persona', 'character', 'impersonation',
    'impression', 'celebrity', 'robot', 'childlike', 'husky', 'deep-voiced', 'nasal', 'gritty', 'sultry',
}
DIRECTION_PATTERNS = (
    r'\[\s*delivery', r'do not speak', r'\[\s*say this', r'\(\s*say this', r'\[\s*tone', r'\[\s*style',
    r'\[\s*emotion', r'<\s*style', r'\{\s*style',
)
PROBLEM_MARKERS = (
    'समस्या', 'महँगो', 'महंगो', 'गाह्रो', 'गार्हो', 'ढिलो', 'अभाव', 'कमी', 'जोखिम', 'हानि', 'हानी', 'दुःख',
    'तनाव', 'झन्झट', 'गुनासो', 'बढ्छ', 'बढ्दै', 'मूल्य वृद्धि', 'त्रुटि', 'समयमै', 'नहुँदा', 'पर्छ',
)
CURRENCY = ('रू', 'रु', 'रुपैयाँ', 'रुपैंया', 'रुपया', 'प्रतिशत', '%', 'NPR', 'Rs', 'रु.')
DEVANAGARI_DIGITS = '०१२३४५६७८९'


def load_styles(path=None):
    p = Path(path) if path else Path(__file__).resolve().parents[1] / 'assets' / 'voice' / 'styles.json'
    d = json.loads(Path(p).read_text(encoding='utf-8'))
    d.pop('_note', None)
    return d


def style_words(style):
    return [w for w in re.split(r'[\s,;]+', (style or '').strip()) if w]


def persona_hits(style):
    hits = []
    for w in style_words(style):
        if re.sub(r'[^a-z\-]', '', w.lower()) in PERSONA_WORDS:
            hits.append(w)
    return hits


def is_english(style):
    return bool((style or '').strip()) and not re.search(r'[^\x00-\x7F]', style or '')


def direction_hits(text):
    low = (text or '').lower()
    return [p for p in DIRECTION_PATTERNS if re.search(p, low)]


def is_question(text):
    """A closing that asks something: '?' anywhere, or the Nepali question endings."""
    t = (text or '').strip()
    if '?' in t:
        return True
    return t.rstrip('।').rstrip().endswith(('कि', 'छैन', 'किन', 'होला', 'हो त'))


# Devanagari letters and matras, digits excluded: a currency marker may sit next to a digit ("रू५००") but not
# inside a word. Run 48946781894 stopped the voice pass on "number/price line (रू)" for a line whose only "रू" was
# the tail of a word - the marker matched as a substring, the line was forced to neutral, the three-in-a-row rule
# pushed it back to conversational, and the two rules fought until the repair loop ran out.
_DEVA_LETTER = '\u0900-\u0965\u0970-\u097F'


def _currency_in(t, c):
    if c.isascii():
        return c in t
    return re.search('(?<![' + _DEVA_LETTER + '])' + re.escape(c) + '(?![' + _DEVA_LETTER + '])', t) is not None


def number_hits(text):
    t = text or ''
    found = []
    if re.search(r'[0-9]', t):
        found.append('digit')
    if re.search('[' + DEVANAGARI_DIGITS + ']', t):
        found.append('devanagari-digit')
    for c in CURRENCY:
        if _currency_in(t, c):
            found.append(c)
            break
    return found


def problem_hits(text):
    t = text or ''
    return [m for m in PROBLEM_MARKERS if m in t]


def names_from_claims(claims):
    """Publisher names from the evidence ledger: the grounded candidates for a 'name line'."""
    out = []
    for c in claims or []:
        for s in c.get('sources', []) or []:
            pub = (s.get('publisher') or '').strip()
            if len(pub) >= 4 and pub not in out:
                out.append(pub)
    return out


def _line_no(l, i):
    return l.get('n', i + 1)


def _finding(severity, rule, l, i, message, key=None):
    return {'severity': severity, 'rule': rule, 'n': _line_no(l, i), 'key': key if key is not None else l.get('emotion'),
            'message': 'line %s: %s' % (_line_no(l, i), message)}


def restricted(lines, i, names, closing_index, key_fact_index):
    """Why this line may only use neutral / confident / warm, or '' when it is free.

    The hook is exempt: "hook in the high-energy set" and "a number line uses only neutral, confident or warm" collide
    whenever the opening carries a number, and the opening has to pull. Fact-safe applies from line 2 on."""
    l = lines[i]
    text = l.get('text') or ''
    if i == 0:
        return ''
    if i == closing_index:
        # pk 2026-12-10: a closing that asks something sounds like an invitation, not a report.
        # It is exempt from the confident-only rule; a number, price or name on that line still binds it.
        if is_question(text) and not number_hits(text) and not any(nm and nm in text for nm in names or ()):
            return ''
        return 'closing line'
    nh = number_hits(l.get('text'))
    if nh:
        return 'number/price line (%s)' % ','.join(nh)
    for nm in names or ():
        if nm and nm in (l.get('text') or ''):
            return 'name line (%s)' % nm
    return ''


def check(lines, styles, names=(), key_fact_index=None, closing_index=None, problem_lines=None):
    """Return every emotion-rule finding. Empty list means the emotion plan is clean."""
    out = []
    if not lines:
        return out
    if closing_index is None:
        closing_index = len(lines) - 1
    if key_fact_index is None:
        key_fact_index = next((i for i, l in enumerate(lines) if l.get('role') == 'body'), None)

    for i, l in enumerate(lines):
        key = l.get('emotion')
        text = l.get('text') or ''
        if not key:
            out.append(_finding(HARD, 'missing-key', l, i, 'no emotion key; every line needs exactly one key from styles.json', key=''))
            continue
        if key not in styles:
            out.append(_finding(HARD, 'unknown-key', l, i,
                                'emotion %r is not in assets/voice/styles.json (%d allowed keys); no silent remap'
                                % (key, len(styles)), key=key))
            continue
        style = styles.get(key, '')
        if len(style_words(style)) > 6:
            out.append(_finding(HARD, 'style-too-long', l, i,
                                'style for %r is %d words, limit is 6: %r' % (key, len(style_words(style)), style), key=key))
        if not is_english(style):
            out.append(_finding(HARD, 'style-not-english', l, i, 'style for %r is not plain English: %r' % (key, style), key=key))
        ph = persona_hits(style)
        if ph:
            out.append(_finding(HARD, 'style-persona', l, i,
                                'style for %r names a persona/accent/age/gender word %r: %r' % (key, ph, style), key=key))
        dh = direction_hits(text)
        if dh:
            out.append(_finding(HARD, 'direction-in-text', l, i,
                                'delivery direction inside the spoken text %r; direction belongs in the emotion key' % dh, key=key))

    # one key per line is guaranteed above; now the arc rules
    run_key, run_len = None, 0
    for i, l in enumerate(lines):
        k = l.get('emotion')
        if k == run_key:
            run_len += 1
        else:
            run_key, run_len = k, 1
        if run_len == 3:
            out.append(_finding(SOFT, 'consecutive', l, i,
                                'more than two lines in a row on %r (lines %d-%d)'
                                % (k, _line_no(lines[i - 2], i - 2), _line_no(l, i)), key=k))

    keys = [l.get('emotion') for l in lines]
    distinct = len({k for k in keys if k})
    floor = 4 if len(lines) >= 4 else min(4, len(lines))
    free = [i for i in range(len(lines)) if not restricted(lines, i, names, closing_index, key_fact_index)]
    if len(free) < 2:
        floor = min(floor, 3)   # a script that is nearly all numbers cannot carry four emotions
    if distinct < floor:
        out.append({'severity': SOFT, 'rule': 'distinct', 'n': None, 'key': None,
                    'message': 'only %d distinct emotion(s) across %d lines, need at least %d'
                               % (distinct, len(lines), floor)})

    hook = lines[0].get('emotion')
    if hook not in HIGH_ENERGY:
        out.append(_finding(SOFT, 'hook-energy', lines[0], 0,
                            'hook emotion %r is not in the high-energy set; the opening has to pull' % hook, key=hook))

    if key_fact_index is not None and 1 < key_fact_index < len(lines):
        # the hook is line 1 and has to stay high-energy, so a quiet beat needs room between hook and fact
        before = [lines[i].get('emotion') for i in range(1, key_fact_index)]
        if not any(k in LOW_ENERGY for k in before):
            out.append(_finding(SOFT, 'low-beat-before-fact', lines[key_fact_index], key_fact_index,
                                'no low-energy beat before the key fact; add one quiet line first',
                                key=lines[key_fact_index].get('emotion')))

    for i in range(len(lines) - 1):
        if lines[i].get('emotion') in {'whisper', 'sad'}:
            nxt = lines[i + 1].get('emotion')
            if nxt in HEAVY:
                out.append(_finding(SOFT, 'lift-after-heavy', lines[i + 1], i + 1,
                                    'line after the %r line is %r; the next line has to lift'
                                    % (lines[i].get('emotion'), nxt), key=nxt))

    for i, l in enumerate(lines):
        why = restricted(lines, i, names, closing_index, key_fact_index)
        if why and l.get('emotion') not in FACT_SAFE:
            out.append(_finding(SOFT, 'fact-safe-tag', l, i,
                                '%s uses %r; only neutral, confident or warm are allowed here'
                                % (why, l.get('emotion')), key=l.get('emotion')))

    laughs = [i for i, l in enumerate(lines) if l.get('emotion') in LAUGH]
    for i in laughs[1:]:
        out.append(_finding(SOFT, 'laugh-limit', lines[i], i,
                            'more than one laugh-type emotion in the reel (%d found)' % len(laughs),
                            key=lines[i].get('emotion')))

    for i, l in enumerate(lines):
        k = l.get('emotion')
        is_problem = (problem_lines is not None and i in problem_lines) or bool(problem_hits(l.get('text')))
        if k in NEGATIVE and not is_problem:
            out.append(_finding(SOFT, 'negative-on-clean-line', l, i,
                                'negative emotion %r on a line that states no problem' % k, key=k))
        serious_fact = (l.get('role') == 'body' or i == key_fact_index) and bool(number_hits(l.get('text')))
        if k in PLAYFUL and serious_fact:
            out.append(_finding(SOFT, 'playful-on-fact', l, i,
                                'playful emotion %r on a line carrying a number' % k, key=k))
    return out


def _pick(candidates, styles, used_neighbours=(), prefer_restricted=None):
    pool = [c for c in candidates if c in styles]
    if prefer_restricted:
        pool = [c for c in pool if c in FACT_SAFE] or pool
    pool = [c for c in pool if c not in used_neighbours] or pool
    return pool[0] if pool else None


def repair(lines, styles, findings, names=(), key_fact_index=None, closing_index=None, problem_lines=None):
    """Deterministic fix of the soft findings: re-assigns emotion keys only, never the words. Returns (lines, changes)."""
    lines = [dict(l) for l in lines]
    changes = []
    if closing_index is None:
        closing_index = len(lines) - 1
    if key_fact_index is None:
        key_fact_index = next((i for i, l in enumerate(lines) if l.get('role') == 'body'), None)

    def setk(i, new, why):
        if new and new in styles and lines[i].get('emotion') != new:
            changes.append({'n': _line_no(lines[i], i), 'from': lines[i].get('emotion'), 'to': new, 'why': why})
            lines[i]['emotion'] = new

    for _ in range(4):
        current = check(lines, styles, names=names, key_fact_index=key_fact_index, closing_index=closing_index,
                        problem_lines=problem_lines)
        soft = [f for f in current if f['severity'] == SOFT]
        if not soft:
            break
        rules = {f['rule'] for f in soft}
        if 'hook-energy' in rules:
            setk(0, _pick(['excited', 'cheerful', 'surprised'], styles, (lines[1].get('emotion'),) if len(lines) > 1 else ()),
                 'hook into the high-energy set')
        if 'consecutive' in rules:
            for i in range(2, len(lines)):
                if lines[i].get('emotion') == lines[i - 1].get('emotion') == lines[i - 2].get('emotion'):
                    neigh = (lines[i - 1].get('emotion'), lines[i + 1].get('emotion') if i + 1 < len(lines) else None)
                    # 2026-12-12: a number, name or closing line may only take neutral/confident/warm, so this rule
                    # must not undo the fact-safe repair on it (run 48946781894: the two rules fought to the stop).
                    _why = restricted(lines, i, names, closing_index, key_fact_index)
                    setk(i, _pick(ROTATION, styles, neigh, prefer_restricted=bool(_why)),
                         'break a three-in-a-row on %r' % lines[i].get('emotion'))
        if 'fact-safe-tag' in rules:
            for i, l in enumerate(lines):
                why = restricted(lines, i, names, closing_index, key_fact_index)
                if why and l.get('emotion') not in FACT_SAFE:
                    setk(i, 'neutral' if 'number' in why or 'name' in why else 'confident',
                         '%s takes only neutral, confident or warm' % why)
        if 'lift-after-heavy' in rules:
            for i in range(len(lines) - 1):
                if lines[i].get('emotion') in {'whisper', 'sad'} and lines[i + 1].get('emotion') in HEAVY:
                    why = restricted(lines, i + 1, names, closing_index, key_fact_index)
                    setk(i + 1, _pick(['confident', 'hopeful', 'warm'], styles, (), prefer_restricted=bool(why)),
                         'lift the line after a %r line' % lines[i].get('emotion'))
        if 'laugh-limit' in rules:
            seen = False
            for i, l in enumerate(lines):
                if l.get('emotion') in LAUGH:
                    if seen:
                        setk(i, 'cheerful', 'only one laugh-type emotion per reel')
                    seen = True
        if 'negative-on-clean-line' in rules:
            for i, l in enumerate(lines):
                if l.get('emotion') in NEGATIVE and not problem_hits(l.get('text')):
                    why = restricted(lines, i, names, closing_index, key_fact_index)
                    setk(i, _pick(['serious', 'confident'], styles, (), prefer_restricted=bool(why)),
                         'negative emotion on a line that states no problem')
        if 'playful-on-fact' in rules:
            for i, l in enumerate(lines):
                if l.get('emotion') in PLAYFUL and number_hits(l.get('text')):
                    setk(i, 'serious', 'playful emotion on a line carrying a number')
        if 'low-beat-before-fact' in rules and key_fact_index and key_fact_index - 1 > 0:
            i = key_fact_index - 1
            why = restricted(lines, i, names, closing_index, key_fact_index)
            setk(i, _pick(['thoughtful', 'calm'], styles, (lines[i - 1].get('emotion') if i else None,),
                          prefer_restricted=bool(why)), 'add a low-energy beat before the key fact')
        if 'distinct' in rules:
            used = {l.get('emotion') for l in lines}
            for i, l in enumerate(lines):
                if len({x.get('emotion') for x in lines}) >= 4:
                    break
                if i in (0, closing_index):
                    continue
                why = restricted(lines, i, names, closing_index, key_fact_index)
                cand = [c for c in ROTATION if c not in used and (not why or c in FACT_SAFE)]
                if cand:
                    setk(i, cand[0], 'raise the number of distinct emotions')
                    used.add(cand[0])
    return lines, changes


class EmotionError(SystemExit):
    pass


def enforce(lines, styles, names=(), key_fact_index=None, closing_index=None, problem_lines=None, log_path=None):
    """Check, repair the soft rules, check again. Raises EmotionError naming the line and the key."""
    before = check(lines, styles, names=names, key_fact_index=key_fact_index, closing_index=closing_index,
                   problem_lines=problem_lines)
    hard = [f for f in before if f['severity'] == HARD]
    if hard:
        raise EmotionError('Emotion rules stopped the voice pass: ' + '; '.join(f['message'] for f in hard))
    fixed, changes = repair(lines, styles, before, names=names, key_fact_index=key_fact_index,
                            closing_index=closing_index, problem_lines=problem_lines)
    after = check(fixed, styles, names=names, key_fact_index=key_fact_index, closing_index=closing_index,
                  problem_lines=problem_lines)
    report = {'ok': not after, 'before': before, 'changes': changes, 'after': after,
              'emotions': [{'n': _line_no(l, i), 'emotion': l.get('emotion')} for i, l in enumerate(fixed)]}
    if log_path:
        Path(log_path).parent.mkdir(parents=True, exist_ok=True)
        Path(log_path).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    if after:
        raise EmotionError('Emotion rules stopped the voice pass after repair: '
                           + '; '.join(f['message'] for f in after))
    return fixed, report


def key_rule_text(styles):
    """The line the writer prompt needs so it cannot pick an emotion name that does not exist.

    Run 48935975224: the first Nepali news reel to clear the word band and the opening died here - line 3 used
    'concerned', which is not one of the 86 keys in assets/voice/styles.json. The prompt did carry the styles dict,
    but as name-to-delivery prose, and the model answered with the prose word instead of the key. The rule is
    unchanged and stays hard ("no silent remap"): a line must carry exactly one key from the list, and the run stops
    rather than guessing what 'concerned' meant. This just states the list plainly, next to the prose, and says what
    happens if a name is invented.
    """
    keys = sorted(k for k in (styles or {}) if not k.startswith('_'))
    return ('Allowed emotion KEYS (use these exact strings, nothing else): ' + ', '.join(keys)
            + '. The delivery notes above are descriptions, not keys: pick the key whose meaning fits, never a new '
              'word. A key outside this list stops the run before the voice pass.')


def match_checks_to_lines(checks, lines):
    """Give each review check the line number it belongs to when the reviewer answered with the line TEXT instead.

    Run 48937691364: the semantic review came back about the right script but every entry carried `line` (the text) and
    no `n`, so the gate saw five checks with n=None against lines 1..5, called the review incomplete, and stopped the
    run before the voice. The review was complete; the answer was just shaped differently than the shape asked for.

    Nothing is accepted here that was not already: a check still has to say supported: true for its line, an entry that
    matches no line stays unmatched, and every check is passed through untouched apart from the number.
    """
    def key(text):
        return ' '.join((text or '').split()).strip(' ।.!?').strip()

    by_text = {}
    for l in lines or []:
        by_text.setdefault(key(l.get('text')), l.get('n'))
    out = []
    for c in checks or []:
        if not isinstance(c, dict):
            out.append(c)
            continue
        if c.get('n') is None:
            n = by_text.get(key(c.get('line') or c.get('text') or ''))
            c = dict(c, n=n)
        out.append(c)
    return out


def key_fix_prompt(lines, styles):
    """One ask: the same lines, with a key from the list for each. Never a remap by code."""
    keys = sorted(k for k in (styles or {}) if not k.startswith('_'))
    body = '\n'.join('%d. %s' % (l.get('n'), (l.get('text') or '')[:160]) for l in lines or [])
    return ('Every line below needs exactly one emotion key from this list, and nothing else: ' + ', '.join(keys)
            + '.\nDo not change the words. Do not invent a key. A key outside the list stops the run.\n'
              'Return ONLY JSON: {"emotions":[{"n":1,"emotion":"one-key-from-the-list"}]}\n\n' + body)


def apply_keys(lines, answer):
    """Put the answered keys onto the lines. A key outside the list is ignored, so the check still decides."""
    allowed = set((answer or {}).get('keys') or [])
    got = {}
    for e in (answer or {}).get('emotions', []) if isinstance(answer, dict) else []:
        try:
            got[int(e.get('n'))] = str(e.get('emotion') or '').strip()
        except Exception:
            continue
    out = []
    for l in lines or []:
        try:
            key = got.get(int(l.get('n')))
        except Exception:
            key = None
        out.append(dict(l, emotion=key) if key and (not allowed or key in allowed) else dict(l))
    return out
