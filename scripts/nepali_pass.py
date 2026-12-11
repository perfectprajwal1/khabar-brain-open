"""Nepali post-language stage.

pk 2026-12-10 via main, quoted: "the English claim stays the evidence unit. Each claim line is still
matched word for word against its source quote, exactly as now. The Nepali line is generated from
that already-verified English claim and carries its claim id... If a Nepali line cannot be traced to
a verified claim, it does not ship."

So this stage runs LAST, after the English script has passed the evidence, writer, contract, drift,
hook and validator gates. It only re-voices those verified lines in Nepali. It cannot add a fact,
and it cannot drop the support of a line:

  - line count, order, emotion and role are copied from the English lines, never taken from the model
  - the claim ids of every line are copied from the English line, never taken from the model
  - every cited claim id must exist in the research ledger AND carry at least one real quote
    (a claim with no quote behind it was never word-for-word verified, so it cannot become Nepali)
  - every number that appears in the English line must appear, as the same digits, in the Nepali line
  - the text must be Devanagari, with only the allowlisted product/UI names left in Latin

Anything else is rejected with the reason, and the reel does not ship. Fail closed, never repair
support.
"""
import json
import re

ALLOWED_LATIN = ['Bitwarden', 'Google', 'Gmail', 'Ctrl', 'Wi-Fi', 'WiFi', 'PDF', 'OTP', 'SMS',
                 'URL', 'PIN', 'Excel', 'Word', 'Docs', 'Sheets', 'Safe Browsing', 'Authenticator']

_DEV = re.compile(r'[\u0900-\u097F]')
_DIGITS = re.compile(r'\d+(?:[.,]\d+)*')


def digit_runs(text):
    """The numbers in a line, as written. Translation may not change, add or drop one."""
    return sorted(_DIGITS.findall(text or ''))


def quoted_claim_ids(claims):
    """Claim ids that carry at least one non-empty source quote: the only ones a Nepali line may cite."""
    ok = set()
    for c in claims or []:
        quotes = [q for s in (c.get('sources') or []) for q in (s.get('quotes') or ([s['quote']] if s.get('quote') else []))]
        quotes += list(c.get('quotes') or [])
        if any(str(q).strip() for q in quotes):
            ok.add(str(c.get('id')))
    return ok


def latin_outside_allowlist(text):
    stripped = text or ''
    for term in ALLOWED_LATIN:
        stripped = re.sub(r'(?<![A-Za-z])' + re.escape(term) + r'(?![A-Za-z])', ' ', stripped)
    return re.findall(r'[A-Za-z]{3,}', stripped)


def check(english_lines, nepali_lines, claims):
    """Every reason the Nepali lines may not ship. Empty list means they may."""
    errs = []
    if len(nepali_lines) != len(english_lines):
        return ['Nepali stage returned %d lines for %d English lines' % (len(nepali_lines), len(english_lines))]
    ids = {str(c.get('id')) for c in claims or []}
    quoted = quoted_claim_ids(claims)
    for en, ne in zip(english_lines, nepali_lines):
        n = en.get('n')
        text = str(ne.get('text') or '').strip()
        if not text:
            errs.append('line %s is empty after translation' % n)
            continue
        if not _DEV.search(text):
            errs.append('line %s has no Devanagari text' % n)
        latin = latin_outside_allowlist(text)
        if latin:
            errs.append('line %s keeps Latin words that must be Devanagari: %s' % (n, ', '.join(sorted(set(latin))[:5])))
        if digit_runs(text) != digit_runs(en.get('text')):
            errs.append('line %s changed its numbers: English %s, Nepali %s' % (n, digit_runs(en.get('text')), digit_runs(text)))
        cited = [str(x) for x in (ne.get('claims') or [])]
        if cited != [str(x) for x in (en.get('claims') or [])]:
            errs.append('line %s no longer carries the claim ids of its verified English line' % n)
        for cid in cited:
            if cid not in ids:
                errs.append('line %s cites unknown claim %s' % (n, cid))
            elif cid not in quoted:
                errs.append('line %s cites claim %s, which has no source quote behind it' % (n, cid))
    return errs


def _prompt(english_lines, topic, previous_errors=None, word_hint=''):
    shape = {'lines': [{'n': 1, 'text': ''}]}
    p = ('Translate each line below into natural spoken NEPALI for a short news reel, the way a young '
         'Nepali creator talks to a friend. Devanagari only; write product and app names in Devanagari too.\n'
         'Rules that are not negotiable:\n'
         '- Keep the same number of lines and the same order. One output line per input line.\n'
         '- Change no fact, no number, no qualifier. Every number stays exactly as the digits in the input.\n'
         '- Add nothing: no new fact, no example, no joke, no opinion, no call to follow.\n'
         '- Keep each line short enough to say in one breath.\n'
         'Reply ONLY JSON: ' + json.dumps(shape) + '\n\n')
    # main 2026-12-11 (GLM R3): name the written shapes at the prompt, so the translator stops producing
    # them instead of being repaired afterwards. Same list the register check measures.
    try:
        from talking_pass_ne import REGISTER as _NE_REGISTER
        _shapes = ', '.join(name for name, _rx in _NE_REGISTER)
    except Exception:
        _shapes = 'भएको छ, रहेको छ, हुनेछ, उक्त, सम्बन्धमा'
    p += ('Never use these written Nepali shapes, a person does not say them out loud: ' + _shapes + '\n'
          'Write the way someone talks to a friend: short spoken sentences, the main thing first, '
          'the explanation after it.\n\n')
    if previous_errors:
        p += ('Your previous attempt was rejected for these reasons. Fix them and translate again:\n- '
              + '\n- '.join(previous_errors[:8]) + '\n\n')
    if word_hint:
        # pk 2026-12-11 via main: one word short of the floor is exactly the case a retry exists for.
        # The floor itself is untouched; only the instruction to the translator changes.
        p += ('Word budget (a hard requirement of this reel, not a style note): ' + word_hint + '\n\n')
    p += 'Topic: ' + str(topic) + '\nLines:\n'
    p += json.dumps([{'n': l.get('n'), 'text': l.get('text')} for l in english_lines], ensure_ascii=False)
    return p


def translate(english_lines, claims, run, topic='', log_path=None, attempts=2, word_hint=''):
    """Returns (nepali_lines, report). report['errors'] non-empty means the reel must not ship."""
    report = {'attempts': [], 'topic': topic}
    errors = []
    for i in range(attempts):
        # llm.run returns (parsed_object, provider_meta) whenever a shape is given - every other shaped
        # caller in the chain unpacks the pair. This stage read the tuple as if it were the object, so the
        # first Nepali line that ever reached this point crashed the build with
        # AttributeError("'tuple' object has no attribute 'get'") instead of translating anything.
        out, _meta = run('nepali', _prompt(english_lines, topic, errors or None, word_hint), temperature=0.2,
                         shape='{"lines":[{"n":1,"text":""}]}')
        got = (out or {}).get('lines') or []
        by_n = {str(x.get('n')): x for x in got if isinstance(x, dict)}
        # structure comes from the verified English lines, never from the model
        lines = []
        for en in english_lines:
            src = by_n.get(str(en.get('n'))) or {}
            lines.append({'n': en.get('n'), 'text': str(src.get('text') or '').strip(),
                          'claims': list(en.get('claims') or []), 'emotion': en.get('emotion'),
                          'role': en.get('role'), 'en_text': en.get('text')})
        errors = check(english_lines, lines, claims)
        report['attempts'].append({'attempt': i + 1, 'errors': errors})
        if not errors:
            report['lines'] = len(lines)
            if log_path:
                open(str(log_path), 'w').write(json.dumps(report, ensure_ascii=False, indent=1))
            return lines, report
    if log_path:
        open(str(log_path), 'w').write(json.dumps(report, ensure_ascii=False, indent=1))
    report['errors'] = errors
    return [], report
