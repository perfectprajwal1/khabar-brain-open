"""Quote-first evidence (pk 2026-12-04 'do that' via main, the Claude+Grok design he pasted).

Code splits fetched pages into sentences; claims and script lines are built from the PICKED
sentences, so every claim is verbatim-backed by construction. The code checker is strict on
numbers (normalized, so 60 seconds == 1 minute), units, dates, names, negation, hedges and
absolutes, and relaxed on filler words and word order. When the two sources' picked sentences
disagree on a checked feature, the FACT is dropped (the autonomous chain tries the next story).
The humanizer falling short never kills a story: brain.py falls back to the un-humanized line.
"""
import re
from strict_evidence import tokens, canonical_tokens, quantities, proposition_tokens, UNIT_ALIASES
_UNIT_VALUES = set(UNIT_ALIASES.values())

ABSOLUTES = {'only', 'most', 'first', 'never', 'every', 'all', 'none', 'always',
             'largest', 'smallest', 'biggest', 'fastest', 'slowest', 'oldest', 'youngest'}
HEDGES = {'about', 'around', 'roughly', 'approximately', 'almost', 'nearly', 'may', 'might',
          'could', 'sometimes', 'often', 'usually', 'likely', 'estimated', 'recorded'}
NEG = {'not', 'no', 'never', 'without', "doesn't", "don't", "cannot", "can't", "isn't", "aren't"}
NUMBER_WORDS = {'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten',
                'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen',
                'eighteen', 'nineteen', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy',
                'eighty', 'ninety', 'hundred', 'thousand', 'million', 'billion', 'trillion',
                'half', 'quarter'}
# A sentence-initial capital is not automatically a name; these starters never are.
STARTER_STOP = {'The', 'A', 'An', 'In', 'It', 'They', 'These', 'This', 'That', 'When', 'If',
                'But', 'So', 'And', 'Most', 'Some', 'Many', 'Every', 'On', 'At', 'For', 'With',
                'From', 'By', 'As', 'Is', 'Are', 'Was', 'Were', 'There', 'Here', 'What', 'Why',
                'How', 'Did', 'Do', 'Does', 'Can', 'Could', 'You', 'Your', 'We', 'Our', 'Their',
                'Its', 'His', 'Her', 'He', 'She', 'One', 'Two', 'Three', 'No', 'Not', 'Never',
                'Always', 'Today', 'Now', 'Then', 'After', 'Before', 'During', 'While',
                'Because', 'Also', 'Just', 'Even', 'Still', 'Only', 'About', 'Around', 'Nearly',
                'Almost', 'Yes', 'Well', 'Picture', 'Imagine', 'Yet', 'Its', 'Their', 'Because',
                'Then', 'Meanwhile', 'However', 'Instead', 'Thus', 'Hence', 'Despite', 'Unlike',
                'Within', 'Across', 'Under', 'Over', 'Above', 'Below', 'Between', 'Among',
                'Through', 'Once', 'Since', 'Until', 'Unless', 'Although', 'Though', 'Whether',
                'Where', 'Which', 'Who', 'Whose', 'Than', 'Such', 'Same', 'Other', 'Another',
                'Each', 'Both', 'Either', 'Neither', 'All', 'Any', 'More', 'Less', 'Few', 'Several',
                'Nothing', 'Something', 'Everything', 'Anything', 'Nobody', 'Someone', 'Everyone'}
_CONVERTED = {'second', 'minute', 'hour', 'mg', 'g', 'kg', 'ml', 'litre'}  # canonical_tokens normalizes these


def split_sentences(text):
    text = re.sub(r'\s+', ' ', text or '').strip()
    parts = re.split(r'(?<=[.!?])\s+(?=[A-Z0-9"\'(])', text)
    return [p.strip() for p in parts if len(p.strip()) >= 20]


def features(text):
    """The checked dimensions of a line or sentence. Everything else (filler, word order)
    is free. Numbers normalized: 60 seconds and 1 minute share one canonical pair."""
    ts = tokens((text or '').replace('%', ' percent'))
    canon = canonical_tokens(text or '')
    norm = {(canon[i], canon[i + 1]) for i in range(len(canon) - 1)
            if re.fullmatch(r'\d+(\.\d+)?', canon[i] or '') and canon[i + 1] in {'time_s', 'mass_mg', 'volume_ml'}}
    years = {t for t in ts if re.fullmatch(r'(1[0-9]\d\d|20\d\d)', t)}
    # a digit followed by a recognized unit is checked as a quantity, not a bare number
    bare = {t for i, t in enumerate(ts)
            if re.fullmatch(r'\d+(\.\d+)?', t)
            and not (i + 1 < len(ts) and UNIT_ALIASES.get(ts[i + 1], ts[i + 1]) in _UNIT_VALUES)}
    # A capitalised word that OPENS a sentence is a starter, not a name: run 48875049785 rejected a line for
    # "name ['Yet'] not in the source sentences" because the stop list was only applied to the very first word of
    # the whole line. Sentence starts are found from the text itself, and the stop list still does the work.
    starts = {m.start(1) for m in re.finditer(r'(?:^|[.!?]\s+)([A-Za-z])', text or '')}
    names = {m.group(0) for m in re.finditer(r'\b[A-Z][a-z]{2,}\b', text or '')
             if not (m.start() in starts and m.group(0) in STARTER_STOP)}
    return {'quantities': {(v, u) for v, u in quantities(text or '') if u not in _CONVERTED} | norm,
            'numbers': (bare - years),
            'number_words': NUMBER_WORDS & set(ts),
            'years': years, 'names': names,
            'negation': bool(NEG & set(ts)),
            'hedges': HEDGES & set(ts), 'absolutes': ABSOLUTES & set(ts)}


def line_supported(line, sentences):
    """Every checked feature of a spoken line must be backed by at least one picked sentence.
    Strict on numbers (normalized), units, dates, names, negation, hedges, absolutes;
    relaxed on filler and word order (pk 2026-12-04)."""
    lf, sf = features(line), features(' '.join(sentences))
    errs = []
    for k, label in [('quantities', 'number/unit'), ('numbers', 'number'), ('number_words', 'number'),
                     ('years', 'year'), ('names', 'name')]:
        missing = lf[k] - sf[k]
        if missing:
            errs.append('%s %s not in the source sentences' % (label, sorted(map(str, missing))[:3]))
    if lf['negation'] and not sf['negation']:
        errs.append('negation not in the source sentences')
    for k in ('hedges', 'absolutes'):
        missing = lf[k] - sf[k]
        if missing:
            errs.append('%s word(s) not in the source sentences: %s' % (k, sorted(missing)))
    return errs


def quotes_disagree(q1, q2):
    """Two-source disagreement on a checked feature drops the FACT, not the story."""
    a, b = features(q1), features(q2)
    if a['quantities'] and b['quantities'] and not (a['quantities'] & b['quantities']):
        return True
    if a['years'] and b['years'] and a['years'] != b['years']:
        return True
    shared = set(proposition_tokens(q1)) & set(proposition_tokens(q2))
    if len(shared) >= 3:
        if a['negation'] != b['negation']:
            return True
        # spelled-out numbers on a shared proposition ('three hearts' vs 'two hearts').
        # Bare digits alone never kill: sources routinely state different aspects of a fact.
        if a['number_words'] and b['number_words'] and not (a['number_words'] & b['number_words']):
            return True
    return False


def validate_ledger(ledger, pages):
    """Validation for quote-first ledgers: the same checks as two_step_script.validate_ledger
    minus the per-source containment run (full_quote_support): the claim IS one source's own
    sentence, and cross-source backing was established by quotes_disagree at build time (pk
    2026-12-04 'do that': the checker is strict on numbers/units/dates/names/negation/hedges/
    absolutes, relaxed on filler and word order). Everything else is unchanged: 2-8 claims,
    unique ids, no duplicate claims, no new URLs, and check_fact per claim (quotes verbatim in
    fetched pages, distinct owners, numbers stated by every source, preview split)."""
    import re as _re
    from fact_rules import check_fact, numbers as _numbers
    from preview_policy import split
    errors = []; claims = ledger.get('claims', [])
    if not 2 <= len(claims) <= 8:
        errors.append('Need2-8 distinct supported claims; never pad facts')
    ids = [c.get('id') for c in claims]
    if len(set(ids)) != len(ids):
        errors.append('Duplicate claim IDs')
    seen = set(); pg = {p['url']: {'status': 'ok', 'text': p['text']} for p in pages}
    for c in claims:
        key = _re.sub(r'\W+', ' ', c.get('text', '').lower()).strip()
        if key in seen:
            errors.append('Duplicate fact')
        seen.add(key)
        sources = c.get('sources', [])
        if any(s.get('url') not in pg for s in sources):
            errors.append('New URL outside fetched source pages')
        e, _ = check_fact({'topic': ledger.get('topic', ''), 'claim': c.get('text', ''),
                           'sources': [{'org': s.get('publisher', ''), 'url': s.get('url', ''),
                                        'quotes': [s.get('quote', '')]} for s in sources]}, pg)
        e, w = split(e, numeric=bool(_numbers(c.get('text', ''))), context='evidence')
        ledger.setdefault('preview_warnings', []).extend(str(c.get('id')) + ': ' + x for x in w)
        errors.extend(str(c.get('id')) + ': ' + x for x in e)
    return errors


def build_ledger(fact, pages):
    """Claims ARE picked sentences (verbatim by construction). Per claim, the claim text is a
    picked sentence whose numbers EVERY source's sentence states (check_fact's numbers rule);
    if no picked sentence qualifies, the claim is dropped, and if too few claims remain the
    FACT is dropped, not the story. Returns (ledger, note)."""
    from fact_rules import numbers as _numbers
    import re as _re
    claims = []
    seen = set()  # normalized claim text (same key validate_ledger uses): two pack claims
                  # that pick the same sentence are one fact, not two (2026-12-05: earth-core,
                  # t-rex, vampire-squid died at 'Duplicate fact' for exactly this)
    for c in fact.get('claims', []):
        srcs = [s for s in c.get('sources', []) if (s.get('quotes') or s.get('quote'))]
        if len(srcs) < 2:
            return None, 'thin'
        q = [(s.get('quotes') or [s.get('quote')])[0] for s in srcs]
        if quotes_disagree(q[0], q[1]):
            return None, 'disagree'
        best = None
        for i, text in enumerate(q):
            n = _numbers(text)
            if all(n <= _numbers(x) for j, x in enumerate(q) if j != i):
                best = text; break
        if best is None:
            continue  # this claim cannot be carried within the numbers rule; drop the claim
        key = _re.sub(r'\W+', ' ', best.lower()).strip()
        if key in seen:
            continue  # identical span already emitted; drop the duplicate, keep the claim count honest
        seen.add(key)
        claims.append({'id': c.get('id'), 'text': best,
                       'sources': [{'publisher': s.get('org') or s.get('publisher', ''),
                                    'url': s.get('url', ''),
                                    'quote': (s.get('quotes') or [s.get('quote')])[0]} for s in srcs]})
    if not 2 <= len(claims) <= 8:
        return None, 'thin'
    return {'topic': fact.get('topic', ''), 'claims': claims}, 'ok'
