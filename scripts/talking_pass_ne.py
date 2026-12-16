#!/usr/bin/env python3
"""Nepali talking pass: rewrite drafted Nepali lines so they sound spoken, and check them.

pk 2026-12-10 via main: "Scirpt should be like talking not reading". The English path has
scripts/talking_pass.py, whose spoken contract is enforced in code. The Nepali path had only
adjectives ("short, breath-length lines", "not overly formal") that nothing checked. This is the
Nepali equivalent, with the rules that actually hold in Nepali, all checked here.

Measurement is Nepali, not English:
  - sentences split on । ? ! and . (a period-only split sees one giant sentence in Nepali)
  - length is per sentence, one idea per sentence, main clause before the subordinate one
  - duration comes from the real rendered audio, never from a words-per-minute guess

Two classes of check, deliberately split:
  BLOCKING (the reel must not ship): fact integrity (digits, number words, claim ids), the register
  list, digits in spoken text, punctuation that never reaches the voice, and audio duration outside
  26 to 35 s for a 30 s target.
  RETRY (repair once, then accept): rhythm and shape. All lines the same length, no line of four
  words or fewer, triads, the same opener twice in a row, more than one number in a sentence, a
  second slogan after the close.

Usage:
  python3 scripts/talking_pass_ne.py demo/story.json --audio new-story-demo/voice.mp3 --out /tmp/ne_talk.json
"""
import json
import re
import subprocess
import sys
from pathlib import Path

MAX_WORDS = 12          # per sentence, one breath
HOOK_MAX_WORDS = 24     # engine/auto_typography.py fits 24 words on the hook card
HOOK_MAX_CHARS = 140    # and 140 characters; the writer must respect the live builder, not the other way round
SHORT_LINE = 4          # at least one line this short, somewhere in the script
TOTAL_WORDS = (70, 75)  # spoken words the whole script needs to fill the 26-35 s band at a talking pace
TARGET_S = 30.0
DURATION_BAND = (26.0, 35.0)

# ---------------------------------------------------------------- BLOCKING: register
# The register list from the skills.sh review plus the officialese named earlier. These are the real
# "reading not talking" lever in Nepali and no skill covers them.
REGISTER = [
    ('भएको छ', re.compile(r'भएको\s*छ')),
    ('रहेको छ', re.compile(r'रहेको\s*छ')),
    ('गरिएको छ', re.compile(r'गरिएको\s*छ')),
    ('गरिनेछ', re.compile(r'गरिनेछ')),
    ('हुनेछ', re.compile(r'हुनेछ')),
    ('पर्नुहुनेछ', re.compile(r'नुहुनेछ')),
    ('पर्ने गरेका छन्', re.compile(r'पर्ने\s*गरेका\s*छन्|गरेका\s*छन्')),
    ('उक्त', re.compile(r'उक्त')),
    ('सम्बन्धमा', re.compile(r'सम्बन्धमा')),
    ('officialese', re.compile(r'सार्वजनिक गर्छ|लागू हुन्छ|लागू गरिन्छ|उपभोक्ता|सूचित गरिन्छ|सम्पन्न भयो')),
    # main 2026-12-10: the नाम-plus-क्रिया shape a person never says, and the written "in quantity" phrase
    ('officialese (noun + कर)', re.compile(r'निर्धारण\s*(?:गर्छ|गरिन्छ|गरिने|हुन्छ|भयो)|निर्धारित\s*(?:गर्छ|गरिन्छ|हुन्छ)|गणना\s*गर्छ|व्यवस्था\s*गर्छ')),
    ('written phrase', re.compile(r'धेरै\s*मात्रामा|ठूलो\s*मात्रामा|मात्रामा\s*बढ|बढेर\s*आउँछ')),
    # main 2026-12-10: a sentence that promises the viewer's reaction ("you will be amazed") is the same species as
    # "let that sink in". The feeling has to come from the fact, not from a claim about it.
    ('promised reaction', re.compile(r'(दङ्ग|अचम्म(?:मा)?|छक्क|चकित|आश्चर्य(?:मा)?|हैरान)\s*(?:पर्नुहुन्छ|पर्नुहुनेछ|पर्नेछ|पर्छ|पर्नेछन्)')),
    ('promised feeling', re.compile(r'तपाईंलाई[^।?]{0,24}(?:लाग्नेछ|लाग्नुहुनेछ)')),
]
HEAVY = re.compile(r'यही कारणले|त्यसकारण|तसर्थ|अतः|यसैगरी|तथापि|साथै')
# main 2026-12-11: तर is the everyday spoken "but"; the written one this list was built for is तथापि.
HEAVY_OPENERS = re.compile(r'^(यही कारणले|त्यसकारण|तसर्थ|अतः|यसैगरी|तथापि|साथै)\s')
INDIRECT_Q = re.compile(r'भनेर.{0,40}लागेको छ')
HONORIFIC_OTHER = re.compile(r'तिमी|तिम्रो|तिमीलाई|हजुर|हजूर')
# A hyphen between two letters is a name joiner the voice says out loud (ट्रयाप-ज, टी-रेक्स), not punctuation:
# flagging it blocked every trap-jaw reel, and the repair pass cannot fix punctuation, so it failed closed.
# A hyphen used as a dash (a space or an edge on either side) is still punctuation that never reaches the voice.
BAD_PUNCT = re.compile(r'[;\[\]{}()/\\|—–*_#<>]|(\*\*)|(\.\.\.)')


def _letterish(ch):
    # str.isalpha() is False for a Devanagari cluster carrying a matra ('टी'), so ask the Unicode category:
    # letters and combining marks both count as part of a word here.
    import unicodedata
    return bool(ch) and unicodedata.category(ch)[0] in ('L', 'M')


def dash_hyphens(text):
    """The hyphens that are dashes rather than name joiners."""
    out = []
    for i, ch in enumerate(text or ''):
        if ch != '-':
            continue
        before = text[i - 1] if i else ''
        after = text[i + 1] if i + 1 < len(text) else ''
        if not (_letterish(before) and _letterish(after)):
            out.append(text[max(0, i - 12):i + 12])
    return out
DIGIT = re.compile(r'[0-9०-९]')

# ---------------------------------------------------------------- RETRY: rhythm and shape
SPOKEN_GLUE = ['त्यसैले', 'अनि', 'हैन', 'नि', 'हेर्नुस्', 'किनभने', 'भने पनि', 'जस्तो', 'अब']
SPOKEN_GLUE_RE = re.compile('|'.join(re.escape(w) for w in SPOKEN_GLUE))
HYPE = re.compile(r'अचम्मको कुरा|यस्तो कुरा सुनाउँछु|पक्कै दङ्ग|विश्वासै नहुने')
SLOGAN = re.compile(r'फलो|लाइक|सब्सक्राइब|शेयर गर्नुहोस्|कमेन्ट गर्नुहोस्')
# 'एक' and 'छ' are left out on purpose: 'एक' is the indefinite article ("एक कुरा") and 'छ' is the verb "is", so
# counting them as numbers rejected good rewrites (main 2026-12-10). Only words that can only mean a number here.
NUMWORD_RE = re.compile(r'\b(दुई|तीन|चार|पाँच|सात|आठ|नौ|दस|एघार|बाह्र|तेह्र|चौध|पन्ध्र|सोह्र|सत्र|अठार|उन्नाइस|बीस|तीस|चालीस|पचास|साठी|सत्तरी|असी|नब्बे|सय|हजार|लाख|करोड|प्रतिशत)\b')
NUMBER_WORD_EN = re.compile(r'\b(one|two|three|four|five|six|seven|eight|nine|ten|hundred|thousand|lakh|crore)\b', re.I)


def split_sentences(text):
    """Nepali danda, question and exclamation marks as well as the full stop."""
    parts = re.split(r'[।?!\.]+', text)
    return [p.strip() for p in parts if p.strip()]


def words(text):
    return [w for w in re.split(r'\s+', text.strip()) if w]


def digits(text):
    return re.findall(r'[0-9०-९]+(?:[.,][0-9०-९]+)?', text)


def number_words(text):
    return sorted(set(NUMWORD_RE.findall(text)) | {w.lower() for w in NUMBER_WORD_EN.findall(text)})


def blocking_hits(text, keep_digits=False):
    hits = []
    for name, rx in REGISTER:
        if rx.search(text):
            hits.append('register: %s' % name)
    if HEAVY.search(text):
        hits.append('register: heavy connector')
    if HEAVY_OPENERS.search(text.strip()):
        hits.append('register: opens on a heavy connector (main point not first)')
    if INDIRECT_Q.search(text):
        hits.append('register: indirect question (भनेर ... लागेको छ)')
    if HONORIFIC_OTHER.search(text):
        hits.append('register: mixed honorific (तपाईं is locked)')
    if BAD_PUNCT.search(text) or dash_hyphens(text):
        hits.append('punctuation that never reaches the voice')
    if DIGIT.search(text) and not keep_digits:
        hits.append('digits in spoken text (say it, do not write it)')
    for s in split_sentences(text):
        if len(words(s)) > MAX_WORDS:
            hits.append('too long for one breath (%d words in "%s", ceiling %d)' % (len(words(s)), s[:28], MAX_WORDS))
    return hits


def _is_signoff(text):
    # main 2026-12-11: the frozen sign-off is the same words on every reel, so a slogan-shaped sign-off must not
    # raise a note every time. The validator owns the English string and frozen_lines_ne owns the Nepali one, which
    # is what a Nepali reel actually closes on ("... तल कमेन्ट गर्नुहोस्।" matches SLOGAN). Either one is exempt.
    if not (text or '').strip():
        return False
    candidates = set()
    try:
        from viral_rules import SIGNOFF
        candidates.add(SIGNOFF.strip())
    except Exception:
        pass
    try:
        import frozen_lines_ne
        candidates.add(frozen_lines_ne.SIGNOFF_NE.strip())
    except Exception:
        pass
    return text.strip() in candidates


# A source phrase opening a line: "नासाका अनुसार ...", "नासा भन्छ ...", "विज्ञानका अनुसार ...".
ATTRIBUTION_FRONT_RE = re.compile(r'^\s*(?:[\u0900-\u097F]+(?:का|को)?\s*अनुसार|[\u0900-\u097F]+\s*भन्छ)')


def retry_hits(lines):
    """Rhythm and shape across the whole script. These ask for one repair, they do not block."""
    hits = []
    texts = [l.get('text', '') for l in lines]
    if not any(len(words(t)) <= SHORT_LINE for t in texts):
        hits.append('no line of %d words or fewer anywhere' % SHORT_LINE)
    if not any(SPOKEN_GLUE_RE.search(t) for t in texts):
        hits.append('no spoken connector anywhere')
    lens = [len(words(t)) for t in texts]
    if len(set(lens)) == 1 and len(lens) > 2:
        hits.append('every line is the same length (%d words)' % lens[0])
    openers = [words(t)[0] for t in texts if words(t)]
    for a, b in zip(openers, openers[1:]):
        if a == b:
            hits.append('same opener twice in a row (%s)' % a)
            break
    # 2026-12-12: the English draft learned to stop leading every line with the source, and this stage put the
    # attribution straight back at the front of three lines (नासाका अनुसार / नासा भन्छ). Soft: one repair, and a
    # line that keeps it still ships, because the fact is intact.
    fronted = [t for t in texts[1:] if ATTRIBUTION_FRONT_RE.match(t or '')]
    if len(fronted) > 1:
        hits.append('%d lines open with the source; put the attribution at the end or say it once' % len(fronted))
    for t in texts:
        for s in split_sentences(t):
            if len(digits(s)) > 1:
                hits.append('more than one number in one sentence ("%s")' % s[:30])
                break
    if texts and SLOGAN.search(texts[-1]) and not _is_signoff(texts[-1]):
        hits.append('slogan after the close')
    if texts:
        # main 2026-12-10, the hook pair: its second sentence has to add the thing that makes the question worth
        # answering. Another question there adds nothing, so the hook is one line, not two. Body cards are free.
        sents = split_sentences(texts[0])
        if len(sents) > 1 and (sents[1].strip().endswith('?') or re.match(r'^(किन|के|कसरी|कहिले|कहाँ)', sents[1].strip())):
            hits.append('hook second sentence is another question, it adds nothing ("%s"); the hook is one line'
                        % sents[1][:30])
        if len(words(sents[0])) > HOOK_MAX_WORDS or len(texts[0].strip()) > HOOK_MAX_CHARS:
            hits.append('hook is %d words / %d characters; the hook card fits %d words and %d characters, shorten the hook'
                        % (len(words(sents[0])), len(texts[0].strip()), HOOK_MAX_WORDS, HOOK_MAX_CHARS))
    for t in texts:
        if HYPE.search(t):
            hits.append('hype instead of information ("%s"); the second sentence of a line has to earn its place' % t[:30])
            break
    total = sum(len(words(t)) for t in texts)
    if not (TOTAL_WORDS[0] - 2 <= total <= TOTAL_WORDS[1] + 3):
        hits.append('script is %d spoken words, the reel needs %d to %d to fill its length'
                    % (total, TOTAL_WORDS[0], TOTAL_WORDS[1]))
    for t in texts:
        # triads: three items joined by commas inside one sentence
        for s in split_sentences(t):
            if s.count(',') >= 2:
                hits.append('triad or list inside one sentence ("%s")' % s[:30])
                break
    return hits


def digit_drift(value, orig):
    """Hard guard, run before every other check: the humanizer may not touch a digit or a number word.

    2026-12-16 (pk via main, 'make it run'): run 49804282377 lost news-69025662 because line 3 changed २०७२ into
    दुई हजार on both attempts. The pronunciation map already says how that year is spoken, so the rewrite had no
    business touching it. This rejects the response on that alone, names the line and the exact string, and runs
    ahead of the register/shape checks so the repair instruction the model sees is the digit rule, not a list.
    """
    lines = value.get('lines') if isinstance(value, dict) else None
    if not isinstance(lines, list) or len(lines) != len(orig):
        return []
    out = []
    for o, n in zip(orig, lines):
        t = (n or {}).get('text', '') if isinstance(n, dict) else ''
        od, nd = digits(o['text']), digits(t)
        if od != nd:
            out.append('line %s: DIGITS CHANGED (%s -> %s); copy every digit exactly as written, never spell it out'
                       % (o['n'], od, nd))
            continue
        ow, nw = number_words(o['text']), number_words(t)
        if ow != nw:
            out.append('line %s: NUMBER WORDS CHANGED (%s -> %s); copy every number word exactly as written'
                       % (o['n'], ow, nw))
    return out


def length_floor(value, orig):
    """Hard guard: a rewrite may not lose words. Run before the band check, like the digit guard.

    2026-12-16 (pk via main, 'make the length rule deterministic'): the pass kept shrinking the script - 69 words in,
    62 then 67 then 56 out - and every shrink was rejected only by the band, which the model then missed again. The
    input count is the floor, so a rewrite below it is refused on that alone and the repair is told the number it has
    to beat. A rewrite may still be refused for the band; this only stops it from getting shorter.
    """
    lines = value.get('lines') if isinstance(value, dict) else None
    if not isinstance(lines, list) or len(lines) != len(orig):
        return []
    have = sum(len(words((n or {}).get('text', ''))) for n in lines if isinstance(n, dict))
    need = sum(len(words(o['text'])) for o in orig)
    if have < need:
        return ['the rewrite is %d spoken words and the input is %d; a rewrite may not lose words, keep at least %d'
                % (have, need, need)]
    return []


def errors(value, orig, keep_digits=False):
    lines = value.get('lines')
    if not isinstance(lines, list) or len(lines) != len(orig):
        return ['talking pass changed the line count']
    errs = []
    for o, n in zip(orig, lines):
        t = n.get('text', '')
        if not t.strip():
            errs.append('line %s: empty' % o['n'])
            continue
        if digits(o['text']) != digits(t):
            errs.append('line %s: DIGITS CHANGED (%s -> %s)' % (o['n'], digits(o['text']), digits(t)))
        if number_words(o['text']) != number_words(t):
            errs.append('line %s: NUMBER WORDS CHANGED (%s -> %s)' % (o['n'], number_words(o['text']), number_words(t)))
        errs += ['line %s: %s' % (o['n'], h) for h in blocking_hits(t, keep_digits)]
    errs += retry_hits(lines)
    return errs


PROMPT = """You are rewriting a short Nepali reel script so it sounds like a person talking to one friend, not a script being read.

Rewrite each numbered line. Keep every fact, every number, every name and every claim id exactly as it is. Never invent, drop or round anything.

Register, checked by code and blocking if broken:
- तपाईं throughout. Never mix in तिमी or हजुर.
- Never write: भएको छ, रहेको छ, गरिएको छ, गरिनेछ, हुनेछ, पर्नुहुनेछ, पर्ने गरेका छन्, उक्त, सम्बन्धमा, सार्वजनिक गर्छ, लागू हुन्छ, उपभोक्ता.
- No heavy connectors (यही कारणले, त्यसकारण, तसर्थ, साथै, तथापि) and never open a line with one.
- No "भनेर ... लागेको छ" construction.
- No digits in the spoken text: write the number the way it is said.
- No dashes, semicolons, brackets, slashes, bold or stage directions.

Shape, checked by code and asked for again if broken:
- One idea per sentence, main clause before the subordinate one. At most %d words per sentence.
- A line may hold two short sentences, each still under that ceiling. Never three.
- If a line has a second sentence, it must add information the first sentence did not have. Never spend a sentence
  telling the viewer how they will feel: no "you will be amazed", no "this will shock you", no promised reaction.
  The feeling has to come from the fact itself. If nothing informational fits, the line is one sentence.
- The whole script must come to %d to %d spoken words; the check accepts %d to %d. Count the words before you
  answer: a script outside that window is sent back, and a rewrite sent back twice is dropped.
  Short sentences, not a shorter reel.
- The input is %d spoken words. Do not lose words: your rewrite must stay at or above the input count and
  inside the window above. Never shorten the script to make it tighter; the input count is the floor.
- At least one line of %d words or fewer, somewhere in the script (somewhere, not on every card).
- At most one number per sentence.
- Repeat the key term rather than cycling synonyms. No triad lists. No slogan or recap after the close.
- Do not open two lines the same way, and do not make every line the same length.
- Never open a line with the source. Put the attribution at the END of the sentence, or say it once and leave the
  other lines bare. Three lines opening with "नासाका अनुसार" / "नासा भन्छ" reads like a citation, not a person.

Reply ONLY JSON: {"lines":[{"n":1,"text":"...","claims":[]}]}
Return exactly %d lines, one per input line, in the same order and with the same n values. Do not merge or split lines.

Lines:
%s"""


def audio_duration(path):
    out = subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                   '-of', 'csv=p=0', str(path)]).decode().strip()
    return float(out)


def _talk_subset(lines, run, log_path=None, max_repairs=2, keep_digits=False):
    """lines: [{'n','text','claims',...}]. Returns (rewritten lines, report).

    Blocking failures are never shipped: the line reverts to its original and the reason is logged as
    ERROR. Rhythm failures alone are accepted once the repairs are spent.
    """
    from bounded_repair import generate, StageRejected
    orig = json.loads(json.dumps(lines))
    _in_words = sum(len(words(l['text'])) for l in orig)
    prompt = PROMPT % (MAX_WORDS, TOTAL_WORDS[0], TOTAL_WORDS[1], TOTAL_WORDS[0] - 2, TOTAL_WORDS[1] + 3,
                       _in_words, SHORT_LINE, len(orig),
                       json.dumps([{'n': l['n'], 'text': l['text']} for l in orig], ensure_ascii=False))
    if keep_digits:
        # main 2026-12-11: the new-story path requires digit identity (nepali_pass enforces it), so the
        # "write the number the way it is said" line contradicts the rule that actually governs there.
        prompt = prompt.replace('- No digits in the spoken text: write the number the way it is said.\n', '')
    try:
        out, meta = generate('humanizer', prompt, lambda p: run('humanizer', p, temperature=0.5),
                             lambda v: digit_drift(v, orig) + length_floor(v, orig) + errors(v, orig, keep_digits),
                             max_repairs=max_repairs, log_path=log_path)
    except StageRejected as exc:
        print('ne talking pass: model could not meet the checks (%s); every line stays as written' % repr(exc)[:200], flush=True)
        return orig, [{'n': o['n'], 'kept': 'original', 'reason': 'rejected after repairs', 'text': o['text']} for o in orig]
    report = []
    for o, n in zip(orig, out['lines']):
        t = n.get('text', '')
        hard = []
        if digits(o['text']) != digits(t):
            hard.append('number changed by the rewrite')
        if number_words(o['text']) != number_words(t):
            hard.append('number word changed by the rewrite')
        hard += blocking_hits(t, keep_digits)
        if hard:
            print('ERROR ne talking pass: line %s reverted: %s' % (o['n'], '; '.join(hard)), flush=True)
            report.append({'n': o['n'], 'kept': 'original', 'reason': '; '.join(hard), 'text': o['text']})
            n['text'] = o['text']
        else:
            soft = [h for h in retry_hits([n]) if h]
            report.append({'n': o['n'], 'kept': 'talking', 'reason': '; '.join(soft), 'text': t})
        n['claims'] = o['claims']
        for k in ('emotion', 'role'):
            if k in o:
                n[k] = o[k]
    return out['lines'], report


def norm_approved(text):
    """The comparison the freeze uses: whitespace and end punctuation do not make a different line."""
    return ' '.join((text or '').split()).strip(' ।.!?').strip()


def talk(lines, run, log_path=None, max_repairs=2, keep_digits=False, approved=None):
    """Approved lines are frozen: their exact text is kept and never sent to the model (main 2026-12-10).

    A daily pipeline that rewrites approved copy drifts the sound, so once pk approves a line its words stay. Only
    the lines he marks, or the lines with no approved text yet, go through the rewrite.
    approved: {n: text}
    """
    # 2026-12-12: the freeze matched the approved script BY LINE NUMBER, so every new reel had its first lines
    # replaced with the approved script's words. Measured on run 48936719185: the Gatlhung tin-roofs reel came out of
    # this pass as the approved electricity-prices script, and the run then died at M02 because the semantic review
    # was checking one script's lines against another's. approved_lines.json freezes by position inside ONE approved
    # script (see scripts/frozen_lines_ne.py); a line is only ever frozen here when it IS the approved text. Same
    # guarantee - approved copy is never rewritten - and no other reel can inherit it.
    approved = {norm_approved(v): v for v in (approved or {}).values() if v}
    keep = [l for l in lines if norm_approved(l.get('text')) in approved]
    work = [l for l in lines if norm_approved(l.get('text')) not in approved]
    out_by_n, rep_by_n = {}, {}
    for l in keep:
        text = approved[norm_approved(l.get('text'))]
        out_by_n[l['n']] = dict(l, text=text)
        rep_by_n[l['n']] = {'n': l['n'], 'kept': 'frozen', 'reason': 'approved text, not rewritten', 'text': text}
    if work:
        sub_out, sub_rep = _talk_subset(work, run, log_path=log_path, max_repairs=max_repairs,
                                        keep_digits=keep_digits)
        for l in sub_out:
            out_by_n[l['n']] = l
        for r in sub_rep:
            rep_by_n[r['n']] = r
    if len(out_by_n) != len(lines):
        raise SystemExit('talking pass lost a line while merging frozen and rewritten lines')
    return [out_by_n[l['n']] for l in lines], [rep_by_n[l['n']] for l in lines]


def register_debt(report):
    """Frozen approved lines that would trip a register rule (main 2026-12-10: approved copy is exempt by
    design, a human sign-off beats a regex, but the debt has to stay visible in the run summary)."""
    debt = []
    for r in report or []:
        if r.get('kept') != 'frozen':
            continue
        for h in blocking_hits(r.get('text', '')):
            debt.append('register debt: line %s is approved copy and not rewritten, but it trips %s' % (r.get('n'), h))
    return debt


def why(text):
    b = blocking_hits(text, keep_digits=False)
    r = retry_hits([{'text': text}])
    return (b + r) or ['already spoken']


def main(argv):
    if len(argv) < 2:
        print('usage: talking_pass_ne.py STORY.json [--audio VOICE.mp3] [--out OUT.json]', file=sys.stderr)
        return 2
    src = Path(argv[1])
    out_path = Path(argv[argv.index('--out') + 1]) if '--out' in argv else None
    audio = Path(argv[argv.index('--audio') + 1]) if '--audio' in argv else None
    story = json.loads(src.read_text(encoding='utf-8'))
    lines = [{'n': i, 'text': c.get('vo') or c.get('headline') or '', 'claims': []}
             for i, c in enumerate(story.get('cards') or [], 1)]
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import llm
    approved = {}
    if '--approved' in argv:
        approved = json.loads(Path(argv[argv.index('--approved') + 1]).read_text(encoding='utf-8'))
        print('talking pass: %d approved line(s) frozen, %d line(s) will be derived'
              % (len(approved), len([l for l in lines if str(l['n']) not in {str(k) for k in approved}])), flush=True)
    rewritten, report = talk(lines, llm.run, log_path='/tmp/ne-talking-log.json', approved=approved)
    rows = []
    for o, r in zip(lines, report):
        rows.append({'n': o['n'], 'before': o['text'], 'after': r['text'], 'kept': r['kept'],
                     'caught': why(o['text']), 'left_blocking': blocking_hits(r['text'])})
    dur = audio_duration(audio) if audio else None
    dur_ok = None if dur is None else (DURATION_BAND[0] <= dur <= DURATION_BAND[1])
    payload = {'lines': rewritten, 'report': report, 'table': rows,
               'audio_s': dur, 'duration_ok': dur_ok, 'duration_band': DURATION_BAND}
    if out_path:
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    if '--freeze' in argv:
        # freeze what was just produced as the approved text: pass it back with --approved next run
        freeze_path = Path(argv[argv.index('--freeze') + 1])
        freeze_path.write_text(json.dumps({str(r['n']): r['after'] for r in rows}, ensure_ascii=False, indent=1),
                               encoding='utf-8')
        print('talking pass: approved text written to %s' % freeze_path, flush=True)
    for row in rows:
        print('--- line %d (%s)' % (row['n'], row['kept']))
        print('  BEFORE: %s' % row['before'])
        print('  AFTER : %s' % row['after'])
        print('  caught: %s' % '; '.join(row['caught']))
        if row['left_blocking']:
            print('  BLOCKING LEFT: %s' % '; '.join(row['left_blocking']))
    if dur is not None:
        print('--- audio: %.2f s (band %s to %s) -> %s' % (dur, DURATION_BAND[0], DURATION_BAND[1],
                                                           'ok' if dur_ok else 'BLOCKS THE REEL'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
