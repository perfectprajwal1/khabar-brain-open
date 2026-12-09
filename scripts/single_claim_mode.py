"""Single-claim mode (pk 2026-12-08, GLM writer fix pasted by pk - 'That is his go for the
writer fix').

Researcher facts carry exactly ONE claim with two source quotes. The model evidence ledger
('pick 2-8 distinct claims') forced the model to invent c2-c4 around that one claim, and
validate_ledger rightly rejected the invented claims - three facts, three write-stage M01
deaths (runs 48012677485 snailfish, 48014113079 solar-system, 48016320854 mars).

For these facts the fix has two parts, exactly as proposed:

1. WRITER-SIDE SINGLE-CLAIM MODE: the evidence ledger IS the one verified claim, built by
   code with zero model calls (build_single_ledger), then validated per claim by the same
   checks validate_ledger runs (validate_single_ledger) minus only the 2-8 claim-count rule.
   The validator (two_step_script.validate_ledger) is untouched.

2. DETERMINISTIC PRE-VALIDATOR FILTER (filter_errors): before a script line is allowed into
   the existing writer checks, its numbers, qualifiers, entities and content words must all
   come from the claim's own two quotes. Number identity reuses the validator's number-set
   normalization (claim_disagreement.signature), so the two sets can never disagree. The
   filter over-blocks rather than invents; the repair loop gets the exact offending bit.

Failure policy: if the filter cannot be satisfied inside the writer's existing repair budget
the fact is skipped for this run with a recorded reason - it is never marked dead and never
gets a third repair (bounded_repair enforces the cap already).
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))

# GLM 2026-12-08: qualifiers a line may use only when a quote itself uses them.
QUALIFIERS = {'every', 'all', 'always', 'never', 'only', 'most', 'best', 'worst',
              'first', 'last', 'biggest', 'smallest', 'fastest', 'oldest', 'largest'}


def _fact_quotes(fact):
    return [q for c in fact.get('claims', []) for s in c.get('sources', [])
            for q in (s.get('quotes') or ([s['quote']] if s.get('quote') else []))]


def quote_vocabulary(quotes):
    """(lowercased quote text, quote number set, quote qualifier set).
    The number set is the validator's own normalization so identities match exactly."""
    from claim_disagreement import signature
    text = ' '.join(quotes).lower()
    quals = {t for t in re.findall(r"[a-z']+", text) if t in QUALIFIERS}
    return text, signature(' '.join(quotes)), quals


def build_single_ledger(fact):
    """The fact's one verified claim as an evidence ledger (publisher/url/quote sources)."""
    c = fact['claims'][0]
    srcs = []
    for s in c.get('sources', []):
        for q in (s.get('quotes') or ([s['quote']] if s.get('quote') else [])):
            srcs.append({'publisher': s.get('org', ''), 'url': s.get('url', ''), 'quote': q})
    return {'topic': fact.get('topic', ''),
            'claims': [{'id': 'c1', 'text': c.get('text', ''), 'sources': srcs}],
            'do_not_state': fact.get('do_not_state', [])}


def build_pack_ledger(fact):
    """pk 2026-12-09 'Loosen it' lane: a pack fact's OWN verified claims as the evidence
    ledger (multi-claim version of build_single_ledger). The model evidence stage kept
    inventing unsupported claims around good pack claims (run 48247227876 crow M01:
    model c1 paired two same-owner sources, c2/c3 were 'plain fact needs an approved
    strong source'). Building from the fact's recorded claims+quotes spends 0 model
    calls and changes no rule: the ledger still faces the unchanged validate_ledger."""
    from strict_evidence import proposition_tokens
    claims = []
    for i, c in enumerate(fact.get('claims', []), 1):
        want = set(proposition_tokens(c.get('text', '')))
        srcs = []
        for s in c.get('sources', []):
            qs = (s.get('quotes') or ([s['quote']] if s.get('quote') else []))
            if not qs:
                continue
            # One entry per (org,url): duplicate-owner entries trip the source-diversity
            # checks. The kept quote is the one covering the most claim tokens (ties: the
            # longer quote), deterministic.
            best = max(qs, key=lambda q: (len(want & set(proposition_tokens(q))), len(q)))
            srcs.append({'publisher': s.get('org', ''), 'url': s.get('url', ''), 'quote': best})
        claims.append({'id': 'c%d' % i, 'text': c.get('text', ''), 'sources': srcs})
    return {'topic': fact.get('topic', ''), 'claims': claims,
            'do_not_state': fact.get('do_not_state', [])}


def validate_single_ledger(ledger, pages, paraphrase=True):
    """The SAME per-claim checks validate_ledger runs (fact_rules.check_fact against the
    fetched pages + strict_evidence quote support + preview split), minus the 2-8 claim-count
    rule - the count is what forced invented claims. Exactly one claim is this mode's
    contract, not a loosening: every per-claim rule still applies at full strength."""
    from fact_rules import check_fact, required_sources, single_nasa, numbers
    from strict_evidence import full_quote_support, full_quote_support_paraphrase
    from preview_policy import split
    errors = []
    claims = ledger.get('claims', [])
    if len(claims) != 1:
        return ['single-claim mode needs exactly 1 claim, got %d' % len(claims)]
    pg = {p['url']: {'status': 'ok', 'text': p['text']} for p in pages}
    support = (lambda c, q, min_quotes=2: full_quote_support_paraphrase(c, q, min_quotes=min_quotes, allow_reorder=True, topic=ledger.get('topic', ''))) if paraphrase else full_quote_support
    for c in claims:
        sources = c.get('sources', [])
        if any(s.get('url') not in pg for s in sources):
            errors.append('New URL outside fetched source pages')
        e, _ = check_fact({'topic': ledger.get('topic', ''), 'claim': c.get('text', ''),
                           'sources': [{'org': s.get('publisher', ''), 'url': s.get('url', ''),
                                        'quotes': [s.get('quote', '')]} for s in sources]}, pg)
        e += support(c.get('text', ''), [s.get('quote', '') for s in sources],
                     min_quotes=(1 if single_nasa(sources) else required_sources(c.get('text', ''))))
        e, w = split(e, numeric=bool(numbers(c.get('text', ''))), context='evidence')
        ledger.setdefault('preview_warnings', []).extend(str(c.get('id')) + ': ' + x for x in w)
        errors.extend(str(c.get('id')) + ': ' + x for x in e)
    return errors


def _line_numbers(text):
    from claim_disagreement import signature
    return signature(text)


def _line_qualifiers(text):
    return {t for t in re.findall(r"[a-z']+", text.lower()) if t in QUALIFIERS}


def _line_entities(text):
    # capitalized mid-line tokens, GLM: proper nouns the script introduces; the first token
    # is exempt (sentence-initial capitalization is not an entity)
    toks = text.split()
    out = []
    for w in toks[1:]:
        c = w.strip('.,!?;:"\'()')
        if re.match(r'^[A-Z][a-z]{2,}$', c) or re.match(r'^[A-Z]{3,}$', c):
            out.append(c)
    return out


def filter_errors(lines, quotes, topic=''):
    """Deterministic pre-validator filter for single-claim mode. Numbers, qualifiers and
    entities on EVERY line - hooks and takeaways included - must come from the claim's own
    quotes (GLM: the three subset rules apply to hooks too; glue words are free). The
    content-word rule mirrors content_drift's own precedent: it binds cited lines only -
    a genuine uncited question hook stays exempt there and stays exempt here. Returns
    targeted messages naming the exact offending bit so the repair loop can fix it."""
    import content_drift
    q_text, q_nums, q_quals = quote_vocabulary(quotes)
    q_content = {content_drift._stem(w) for w in content_drift._content_words(' '.join(quotes))[0]}
    tstems = {content_drift._stem(w) for w in content_drift._content_words(topic)[0]} if topic else set()
    errs = []
    for l in lines:
        t = l.get('text', '')
        if not t:
            continue
        bits = []
        for n in sorted(_line_numbers(t) - q_nums):
            bits.append("number '%s' not in the source quotes" % n)
        for w in sorted(_line_qualifiers(t) - q_quals):
            bits.append("qualifier '%s' not in the source quotes" % w)
        for e in _line_entities(t):
            if e.lower() not in q_text and content_drift._stem(e.lower()) not in tstems:
                bits.append("entity '%s' not in the source quotes" % e)
        if l.get('claims'):
            for w in sorted(content_drift._stem(x) for x in content_drift._content_words(t)[0]):
                if w not in q_content and w not in tstems:
                    bits.append("word '%s' not in the source quotes" % w)
        if bits:
            errs.append('line %s: %s' % (l.get('n', '?'), '; '.join(bits[:6])))
    return errs
