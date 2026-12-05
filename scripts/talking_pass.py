"""Talking pass for composed fact scripts (pk 2026-11-29: the reel "sounds like AI
reading, not talking"; standing rule since 11-27: talking style, system-written).

The deterministic composer (fact_composer) speaks in verbatim source quotes, which
read like a document. This pass rewrites each composed line into spoken English with
a bounded repair loop, then verifies every guard the fact gate uses. A claim line
whose reword leaves the cited quotes falls back to the composer's verbatim text for
that line only, so the pass can never make the script less grounded.

Rules folded in from the two repos pk approved reading (2026-11-29):
- Melvynx/video-agent-skills skills/studio-script/references/script-rules.md + humanize.md:
  one sentence per line, 4 to 15 words (one breath); talk to one person ("you");
  sentence lengths vary; contractions fine; every fact, number and name survives
  unchanged; at most one false contrast.
- ThomasPraun/spoken-script references/orality.md: main point first, active verbs,
  repeat the key term instead of synonym swaps, one number per sentence, no
  parentheses / semicolons / dashes (written-language tools), signposts allowed,
  prefer the word you would say to a friend.
"""
import json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (str(HERE), str(HERE.parent / 'validator')):
    if p not in sys.path:
        sys.path.insert(0, p)

import content_drift
import fact_rules
import viral_rules

TALKING_PROMPT = """You are a humanizer for spoken English fact reels. Rewrite each line so it sounds like a friend telling a friend something surprising, never like a document read aloud.
Hard keeps (code checks every one): the same number of lines, every line's claim id list, every digit exactly as written (never add, drop, reformat or spell out a digit), every number word (one, two, three, half, quarter...), every qualifier like recorded or detectable, every scope word (largest, first, only, most, all, ever), the emotion field, and the proper nouns (Mount Pinatubo stays Mount Pinatubo).
Spoken rules: one sentence per line, 4 to 15 words (one breath). Main point first, then detail. Active verbs. Talk to one person ("you" is fine). Contractions are fine. Never use parentheses, semicolons or dashes: say it instead ("half a degree, Fahrenheit," not "(Fahrenheit scale)"). One number per sentence. Repeat the key word instead of swapping in synonyms. Spoken connectors carry no new fact (so, and, which means, the thing is, here's the part). A short line after a long one is good speech. No new facts, no jokes, no slang.
Never add list voice (firstly, next up, moving on), written-only connectors (however, moreover, thus, therefore, whereas, regarding, furthermore, additionally), noun phrasing (occurred, an increase in) or AI phrases (delve, unpack, mind-blowing, a testament to, plays a crucial role). The hook keeps its number or concrete noun, never opens on a filler word, and never uses because.
Line 1 is the hook: keep its number and its punch. Lines with no claims are reactions or the closer: keep them short and spoken.
Reply ONLY JSON: {"lines":[{"n":1,"text":"...","claims":[...],"emotion":"...","role":"..."}]}"""

_NUMWORD_RE = {w: re.compile(r'\b' + w + r'\b') for w in fact_rules.NUMWORDS + ['half', 'quarter']}


def _numwords(text):
    t = fact_rules.norm(text)
    return sorted(w for w, r in _NUMWORD_RE.items() if r.search(t))


def _scope_missing(old, new):
    out = []
    for sw in fact_rules.SCOPE:
        if re.search(r'\b' + re.escape(sw) + r'\b', old.lower()) and not re.search(r'\b' + re.escape(sw) + r'\b', new.lower()):
            out.append(sw)
    return out


VERIFY_PROMPT = """You are a fact-preservation checker for spoken rewordings. For each numbered pair, decide whether the REWORD keeps every fact, number, qualifier and scope of the ORIGINAL and adds nothing new.
Synonyms, reordering and contractions are fine. Not fine: a changed, added or dropped fact; a changed or added digit or number word; a dropped qualifier (recorded, detectable); a dropped or weakened scope word (largest, first, only, most, all, ever); a changed proper noun.
Reply ONLY JSON: {"checks":[{"n":1,"ok":true},{"n":2,"ok":false,"problems":["what changed"]}]}
PAIRS:
%s"""


_APPROX = ['about', 'around', 'roughly', 'nearly', 'almost', 'approximately', 'at least', 'at most', 'up to', 'as much as', 'more than', 'less than', 'over', 'under']


def _approx_missing(old, new):
    # An approximator the source wrote must stay: dropping "about" turns an estimate into an exact claim.
    out = []
    for w in _APPROX:
        r = re.compile(r'\b' + w + r'\b')
        if r.search(old.lower()) and not r.search(new.lower()):
            out.append(w)
    return out


def talk(script, claims, run, topic='', log_path=None, long_form=False):
    """script: composed {'lines': [...]}; claims: research['claims']; run: llm.run.
    Returns (human, meta, report). Never raises on model drift: bounded repair, then a
    semantic fact-preservation check, then per-line verbatim fallback."""
    from bounded_repair import generate, StageRejected
    from two_step_script import unsupported_guarantees, digit_drift
    orig = json.loads(json.dumps(script['lines']))

    def errors(value):
        lines = value.get('lines')
        if not isinstance(lines, list) or len(lines) != len(script['lines']):
            return ['Talking pass changed the line count']
        errs = []
        for o, n in zip(script['lines'], lines):
            t = n.get('text', '')
            if o['claims'] != n.get('claims'):
                errs.append('line %s: claim ids changed' % o['n'])
            if re.findall(r'\d+(?:\.\d+)?', o['text']) != re.findall(r'\d+(?:\.\d+)?', t):
                errs.append('line %s: digits changed' % o['n'])
            if _numwords(o['text']) != _numwords(t):
                errs.append('line %s: number words changed' % o['n'])
            miss = _scope_missing(o['text'], t)
            if miss:
                errs.append('line %s: scope words dropped: %s' % (o['n'], ', '.join(miss)))
            amiss = _approx_missing(o['text'], t)
            if amiss:
                errs.append('line %s: approximation words dropped: %s' % (o['n'], ', '.join(amiss)))
            if re.search(r'[();—–]', t):
                errs.append('line %s: written-language punctuation (parenthesis, semicolon or dash)' % o['n'])
            if len(t.split()) > 18:
                errs.append('line %s: too long to say in one breath (%d words)' % (o['n'], len(t.split())))
            added = sorted(set(viral_rules.style_hits(t)) - set(viral_rules.style_hits(o['text'])))
            if added:
                errs.append('line %s: reword added written/AI phrasing: %s' % (o['n'], ', '.join(added)))
            if o['n'] == 1 and n['text'] != o['text']:
                errs += ['hook: ' + e for e in viral_rules.hook_errors(t)]
        errs += unsupported_guarantees(lines, claims) + digit_drift(lines, claims)
        if long_form:
            # GLM 2026-12-05 prediction 3 (pk 'ask glm'): the 75-95 word band is enforced again
            # AFTER this stage, where no repair is left (run 47485552759 died at 73 words).
            # Face the band here, where a rejected attempt still falls back to verbatim lines.
            words = sum(len(l.get('text', '').split()) for l in lines)
            if not (75 <= words <= 95):
                errs.append('Talking pass left the script outside the 75-95 word band (%d words)' % words)
        if topic:
            # Same shape: a rewrite that drops the line carrying a topic word fails the drift
            # topic check after this stage; reject it here so the verbatim line stands.
            import content_drift
            missing = content_drift.check_topic(topic, lines)
            if missing:
                errs.append('Talking pass lost topic words: ' + ', '.join(missing))
        return errs

    prompt = TALKING_PROMPT + '\nLines:\n' + json.dumps(orig, ensure_ascii=False)
    try:
        human, m = generate('humanizer', prompt, lambda p: run('humanizer', p, temperature=0.5),
                            errors, max_repairs=2, log_path=log_path)
    except StageRejected as exc:   # provider/request errors still propagate; the talking pass is polish: if the model cannot meet the hard keeps, the verbatim script stands
        print('talking pass: model could not meet the hard keeps (%s); every line stays verbatim' % repr(exc)[:200], flush=True)
        human, m = {'lines': json.loads(json.dumps(orig))}, {'provider': 'none', 'model': 'none', 'role': 'humanizer', 'note': 'verbatim fallback after rejected rewrites'}
    changed = [(o, n) for o, n in zip(orig, human['lines']) if o['claims'] and n['text'] != o['text']]
    ok = {}
    if changed:
        pairs = '\n'.join('%d. ORIGINAL: %s\n   REWORD: %s' % (o['n'], o['text'], n['text']) for o, n in changed)
        try:
            verdict, _vm = run('factcheck', VERIFY_PROMPT % pairs, temperature=0.0)
            for c in verdict.get('checks', []):
                ok[c['n']] = (bool(c.get('ok')), '; '.join(c.get('problems', [])))
        except Exception as exc:
            print('talking pass: fact-preservation check unavailable (%s); changed claim lines stay verbatim' % repr(exc)[:160], flush=True)
    report = []
    for o, n in zip(orig, human['lines']):
        if o['claims'] and n['text'] != o['text']:
            good, why = ok.get(o['n'], (False, 'no verdict (checker failed): staying verbatim'))
            if not good:
                report.append({'n': o['n'], 'kept': 'verbatim', 'reason': why or 'fact check failed', 'text': o['text']})
                n['text'] = o['text']
            else:
                report.append({'n': o['n'], 'kept': 'talking', 'text': n['text']})
        else:
            report.append({'n': o['n'], 'kept': 'talking', 'text': n['text']})
        if not o['claims'] and n['text'] != o['text']:   # fixed uncited lines (re-hook, sign-off) are never reworded
            report[-1] = {'n': o['n'], 'kept': 'fixed', 'reason': 'uncited fixed line stays word for word', 'text': o['text']}
            n['text'] = o['text']
        n['emotion'], n['role'] = o['emotion'], o.get('role', '')
    # The content-drift gate runs later and blocks the story, so a reword that adds words the cited quote lacks reverts to verbatim here.
    try:
        import content_drift
        for i, (o, n) in enumerate(zip(orig, human['lines'])):
            if o['claims'] and n['text'] != o['text'] and content_drift.check_lines([n], claims):
                words = sorted(w for _n, ws in content_drift.check_lines([n], claims) for w in ws)
                n['text'] = o['text']
                report[i] = {'n': o['n'], 'kept': 'verbatim', 'reason': 'reword added words the cited quote lacks: ' + ', '.join(words), 'text': o['text']}
    except ImportError:
        pass
    if topic:   # every topic word must survive somewhere (composer guard, kept after the pass).
        by_n = {o['n']: o for o in orig}
        for _ in range(len(human['lines'])):   # revert only the changed lines that carry the lost words; orig always passes, so this converges
            missing = content_drift.check_topic(topic, human['lines'])
            if not missing:
                break
            best, best_cov = None, 0
            for o in orig:
                n = next(x for x in human['lines'] if x['n'] == o['n'])
                if n['text'] == o['text']:
                    continue
                cov = sum(1 for w in missing if w in o['text'].lower())
                if cov > best_cov:
                    best, best_cov = o['n'], cov
            if best is None:
                break
            n = next(x for x in human['lines'] if x['n'] == best)
            n['text'] = by_n[best]['text']
            for r in report:
                if r['n'] == best:
                    r.update({'kept': 'verbatim', 'reason': 'topic words lost: ' + ', '.join(missing), 'text': n['text']})
    return human, m, report
