#!/usr/bin/env python3
"""Candidate fix: an explicitly opt-in path where one primary official document carries its own printed figures.

Status: CANDIDATE, off by default, imported by nothing in production. `PRIMARY_DOC_HOSTS` is empty, and `build` and
`verify` refuse every host unless the caller passes one in `allow_hosts`. Adding a host is a trust decision, not a
code change, so no host is added here.

Why this shape (GLM, relayed by main 2026-12-13, and pk's question before it): for statistics an institution
publishes about itself - policy rates, reserves, prices - a genuinely independent second source usually does not
exist. Two outlets repeating the same release are two publications of one claim, not two measurements. The honest
form is to state the institution's own figure, in its own words, with the document named on screen and in the
voice, rather than to keep a second mouth that implies a corroboration nobody performed.

What this path adds, and what it does not:
  * It only ever states a sentence the document itself prints. The claim text and its quote are the same verbatim
    sentence, so the number, the unit and the period cannot be transcribed wrong - a wrong one is not in the text.
  * It refuses a claim with no numeral, no unit or no period marker, because a figure without a period is the
    commonest way a true number becomes a false claim.
  * It refuses any claim whose quote is not found verbatim in the extracted text, so a hand-edited or rewritten
    claim cannot ride in on the strength of the document.
  * It does NOT verify the institution's arithmetic, and it does not turn one document into corroboration. Every
    entry it builds carries the attribution the reel must speak.

PDF text must be extracted in raw mode: pdftotext -layout splits Devanagari conjuncts ("रहे को" for "रहेको"),
which breaks every verbatim comparison.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'validator'))

# Empty on purpose. A caller that wants a host must name it, and that is the trust decision.
PRIMARY_DOC_HOSTS: tuple[str, ...] = ()

# A figure is only a claim if it also says what it measures, in what unit, for which period.
UNITS = ('प्रतिशत', 'महिना', 'खर्ब', 'अर्ब', 'करोड', 'रुपैयाँ', 'गुणा', 'अंक', 'दिन')
PERIODS = ('आर्थिक वर्ष', 'वार्षिक', 'विन्दुगत', 'असोज', 'मंसिर', 'साउन', 'भदौ', 'कात्तिक', 'पुस', 'माघ',
           'फागुन', 'चैत', 'बैशाख', 'जेठ', 'असार', '२०८०', '२०८१', '२०८२', '२०८३', '२०८४')
DEV_DIGIT = re.compile(r'[०-९]')


def pdf_text(path) -> str:
    """The document's text in raw mode. Raises with the command's own error when poppler is missing."""
    out = subprocess.run(['pdftotext', '-raw', str(path), '-'], capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError('pdftotext failed: ' + (out.stderr or '').strip()[:200])
    return out.stdout


# A consonant and its vowel sign are one cluster; a space between them is an extraction artifact ("क ु ल" for
# "कुल"), never a word boundary. Healing it is required: such a sentence would be spoken or printed with a stray gap.
_SPLIT_MATRA = re.compile('([\u0915-\u0939\u0958-\u095f]) ([\u093e-\u094c\u0962\u0963])')


def heal(text: str) -> str:
    """Rejoin consonant-plus-vowel-sign pairs the extractor split, then reflow."""
    prev = None
    while prev != text:
        prev = text
        text = _SPLIT_MATRA.sub(r'\1\2', text)
    return ' '.join(text.split())


def _sentences(text: str) -> list[str]:
    """Whole sentences. The page is reflowed first: a PDF breaks a sentence across lines, and a fragment
    passes every shape test while missing its subject."""
    flat = heal(text or '')
    return [x.strip() for x in flat.split('।') if x.strip()]


# A vowel sign on its own is never a word, so a standalone one is extraction damage. Single consonants are NOT
# damage: "र" (and), "छ" (is) and "त" are ordinary Nepali words and flagging them would throw away good sentences.
_STANDALONE_MATRA = set('ािीुूृेैोौंँः')


def damaged(sentence: str) -> bool:
    return any(t in _STANDALONE_MATRA for t in sentence.split())


def clean(sentence: str) -> bool:
    """No single-character token at all. Used to prefer undamaged sentences when there is a choice."""
    return not any(len(t) == 1 for t in sentence.split())


def shape_problem(sentence: str) -> str | None:
    """Why this sentence cannot be a single-source figure, or None when it can."""
    if damaged(sentence):
        return 'extraction split a word'
    if not DEV_DIGIT.search(sentence):
        return 'no numeral'
    if not any(u in sentence for u in UNITS):
        return 'no unit'
    if not any(p in sentence for p in PERIODS):
        return 'no period'
    if not 30 <= len(sentence) <= 220:
        return 'length %d outside 30 to 220' % len(sentence)
    return None


def extract(text: str, url: str, host: str, allow_hosts, topic: str = '', limit: int = 8) -> tuple[dict | None, str]:
    """An entry made only of the document's own sentences. Returns (entry|None, reason)."""
    if host not in tuple(allow_hosts):
        return None, 'host %s is not opted in for primary-document claims' % host
    usable = []
    skipped = {}
    for s in _sentences(text):
        why = shape_problem(s)
        if why:
            skipped[why] = skipped.get(why, 0) + 1
            continue
        if s not in usable:
            usable.append(s)
    # Prefer sentences the extractor left whole; a stray one-letter gap would be spoken and printed.
    picked = [s for s in usable if clean(s)][:limit]
    if len(picked) < 2:
        picked = usable[:limit]
    if len(picked) < 2:
        return None, 'only %d usable figures (skipped: %s)' % (len(picked), skipped)
    entry = {
        'id': 'doc-' + str(abs(hash(url)) % 10 ** 8),
        'topic': (topic or _sentences(text)[0])[:120],
        'sources': [{'org': host, 'url': url, 'quotes': picked[:1]}],
        'claims': [{'id': 'c%d' % (i + 1), 'text': s,
                    'sources': [{'publisher': host, 'url': url, 'quote': s}]} for i, s in enumerate(picked)],
        'attribution': {'must_say': host, 'document': url,
                        'screen': 'स्रोत: ' + host + ', ' + (topic or '')},
        'primary_document': {'host': host, 'url': url},
    }
    return entry, 'ok: %d printed figures' % len(picked)


def verify(entry: dict, text: str, allow_hosts) -> list[str]:
    """Admission for a primary-document entry. Re-checks every claim against the document's own text."""
    errors = []
    doc = (entry.get('primary_document') or {})
    host, url = doc.get('host'), doc.get('url')
    if host not in tuple(allow_hosts):
        errors.append('host %s is not opted in for primary-document claims' % host)
    if not entry.get('attribution', {}).get('must_say'):
        errors.append('entry carries no attribution for the voice')
    claims = entry.get('claims') or []
    if not 2 <= len(claims) <= 8:
        errors.append('Need2-8 distinct printed figures; got %d' % len(claims))
    flat = heal(text or '')
    for c in claims:
        quote = ((c.get('sources') or [{}])[0] or {}).get('quote', '')
        if quote != c.get('text'):
            errors.append('%s: the claim text is not the quoted sentence' % c.get('id'))
        if quote not in flat:
            errors.append('%s: quote not found verbatim in the document' % c.get('id'))
        why = shape_problem(quote)
        if why:
            errors.append('%s: %s' % (c.get('id'), why))
    if errors:
        return errors
    import topic_supply as ts
    ledger = {'topic': entry.get('topic', ''), 'claims': claims}
    ok, why = ts.can_support(ledger, 'ne', path='news')
    if not ok:
        errors.append(why or 'material too thin')
    return errors
