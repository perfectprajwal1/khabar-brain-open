"""Deterministic fact-reel composer (pk 2026-11-29 "Build it", Nemotron-reviewed design).

The pipeline builds the script from the ledger claims itself. No model writes any
spoken word: code picks the strongest claim for the hook, one claim per body line,
and a fixed uncited closer. Zero drift and exact digits by construction; the same
validators (digit_drift, content_drift, unsupported_guarantees) still verify output.

General by design: works for any fact whose ledger claims carry verbatim quotes
(USGS, NASA, any official page). A new story = a new fact entry, no new code.
"""
import os, re, sys, zlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
from viral_rules import SIGNOFF, REHOOK

def _rehook_pos(ls, n_final):
    """pk 2026-12-05 (via main): the re-hook must never cut a sentence - heard aloud,
    'The silica deposition that takes place / But that's not the full story. / from the
    membrane bound vesicle...' stumbles. Choose a gap (insert position, before ls[p]) at a
    clean sentence boundary inside the contract band: the line before ends with terminal
    punctuation, or the line after starts uppercase (verbatim slices keep the source's case
    and punctuation). Middlemost clean body gap wins; the middle body gap is the fallback
    when no gap in the band is clean. n_final counts the sign-off appended after tuning."""
    bodies = [i for i, l in enumerate(ls) if l.get('role') == 'body']
    if not bodies:
        return None
    mid = bodies[len(bodies) // 2]
    def _clean(p):
        prev_ok = p > 0 and ls[p - 1]['text'].rstrip().endswith(('.', '?', '!'))
        next_ok = p < len(ls) and ls[p]['text'][:1].isupper()
        return prev_ok or next_ok
    gaps = [p for p in bodies if 0.30 <= p / max(1, n_final - 1) <= 0.70 and _clean(p)]
    return min(gaps, key=lambda p: (abs(p - mid), p)) if gaps else mid



# Approved fact-free reaction lines (GLM glm10 Decision 1, 2026-12-05). Each passes
# viral_rules.uncited_errors (<=12 words, no digit, no number word) and carries no scope word,
# name, date, cause or claim. Inserted ONLY when the workflow sets KB_FIXED_LINES=1.
# pk 2026-12-11 dropped 'That detail is worth a pause.': it repeated the picture-that line in other words and
# has no short Nepali equivalent, so it has no frozen Nepali and must not be emitted.
FIXED_LIBRARY = ('And that is the strange part.', 'It does not stop there.',
                 'Picture that for a moment.', 'And there is more.')

SUPERLATIVES = ('largest', 'biggest', 'first', 'oldest', 'deadliest', 'deepest', 'most',
                'smallest', 'fastest', 'strongest', 'highest', 'longest')
CLOSERS = ('How about that?', 'Did you see that coming?', 'Wild, right?')
# Bare intensifiers an uncited question may carry without asserting a fact.
SAFE_TOPIC_QUESTIONS = {'ever': 'Ever heard that before?', 'never': 'Never seen anything like it?',
                        'really': 'Really. Did you see that coming?'}


MONTHS = ('january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september',
          'october', 'november', 'december', 'jan', 'feb', 'mar', 'apr', 'jun', 'jul', 'aug', 'sep', 'sept', 'oct', 'nov', 'dec')
QUALIFIERS = ('as much as', 'at least', 'up to', 'more than', 'less than', 'about', 'nearly', 'almost',
              'over', 'under', 'roughly', 'around', 'approximately')
_STOP_AFTER = {'a', 'an', 'the', 'at', 'in', 'on', 'of', 'for', 'by', 'during', 'since', 'from', 'with', 'and', 'or', 'to',
               'is', 'are', 'was', 'were', 'has', 'have', 'had', 'that', 'which', 'when', 'than', 'while', 'as', 'its', 'their'}
# Participles a lead clause can never end on either: they dangle once the connector or auxiliary
# after them is trimmed away ("...and is said to."). Trimming only ever drops words, so the
# remaining clause stays verbatim and still ends clean.
_DANGLING_FINAL = {'be', 'been', 'being', 'said', 'made', 'known', 'called', 'named', 'considered',
                   'deemed', 'believed', 'found', 'given', 'taken', 'held', 'left', 'seen', 'used',
                   'based', 'described', 'regarded', 'dubbed', 'termed'}


def _tokens(text):
    # Mirrors engine/auto_typography.tokens exactly (hook-uniqueness pre-check).
    return re.findall(r"[a-z]+(?:'[a-z]+)?|[0-9]+", text.lower())


def _undangle(words):
    ws = list(words)
    while ws and ws[-1].strip('.,();"\'').lower() in _STOP_AFTER | _DANGLING_FINAL:
        ws.pop()
    return ws
_NUM_RE = re.compile(r'\d[\d,]*(?:\.\d+)?%?')


def _headline_nums(text):
    """Numbers that can lead a hook: not part of a date and not a bare year. Returns [(span, start, end)]."""
    out = []
    for m in _NUM_RE.finditer(text):
        span = m.group(0).rstrip(',')
        before = re.findall(r"[A-Za-z]+", text[:m.start()])[-1:]
        after = re.findall(r"[A-Za-z]+", text[m.end():])[:1]
        digits = span.replace(',', '')
        if before and before[0].lower() in MONTHS:
            continue                                    # "June 15"
        if after and after[0].lower() in MONTHS:
            continue                                    # "15 June"
        if re.fullmatch(r'(1[0-9]|20)\d\d', digits) and ',' not in span:
            continue                                    # a bare year
        if re.match(r',\s*(1[0-9]|20)\d\d\b', text[m.end():]) and before and before[0].lower() in MONTHS:
            continue
        out.append((span, m.start(), m.end() - (1 if m.group(0).endswith(',') else 0)))
    return out


def _num_span(text):
    h = _headline_nums(text)
    return h[0][0] if h else None


def _score(claim):
    t = claim['text'].lower()
    return (3 if _num_span(t) else 0) + (2 if any(w in t for w in SUPERLATIVES) else 0)


_CLAUSE_CUT = re.compile(r'(?<!\d)[,;:—()](?!\d)|\b(?:because|which|that|while|when|where|and|but|so|then)\b', re.I)  # no clause cut on a thousands separator (1,350)


def _convo_score(text):
    """Lever 3 (GLM 2026-12-05, pk via main): rank candidate body slices by conversational
    markers before composing - contractions, direct address, questions, and clauses of
    4-9 words. Science quotes rarely carry contractions or 'you', so clause shape is the
    working signal. Ranking only REORDERS cited claims; evidence support is untouched."""
    t = text
    score = 0.0
    if '?' in t:
        score += 2.0
    if re.search(r"\w+['’](?:ll|re|ve|d|s|t)\b", t.lower()):
        score += 2.0
    if re.search(r'\b(?:you|your|we|us)\b', t.lower()):
        score += 1.5
    clauses = [c for c in _CLAUSE_CUT.split(t) if c.split()]
    if clauses:
        score += 3.0 * sum(1 for c in clauses if 4 <= len(c.split()) <= 9) / len(clauses)
    # Melvynx script-rules (MIT, lifted 2026-12-05): "concrete beats abstract - a tool
    # name, a number, a place" and "proof before 8s": a claim carrying a number reads
    # spoken and lands early in the body via this ranking. Generic marker only.
    if _num_span(t):
        score += 0.75
    score += 0.25 * min(2, sum(1 for w in t.split()[1:] if w[:1].isupper()))  # named things
    score -= 1.0 * t.count('(')                      # parentheticals read as written prose
    score -= sum(1.0 for s in re.split(r'[.!?]+', t) if len(s.split()) > 14)
    return score


def _number_hook(text):
    """Number-first hook from quote words only: [qualifier] NUMBER [following noun phrase], e.g.
    "About 1,350 potentially active volcanoes". Keeps the qualifier right before the number so the hook
    never strengthens the source. Returns None when no clean phrase exists (caller falls back)."""
    h = _headline_nums(text)
    if not h:
        return None
    span, s, e = h[0]
    pre = text[:s].lower().rstrip()
    qual = next((q for q in QUALIFIERS if pre.endswith(q) and (len(pre) == len(q) or not pre[-len(q) - 1].isalpha())), '')
    follow = []
    for w in text[e:].split():
        bare = w.strip('.,;:()"\'').lower()
        if not bare or bare in _STOP_AFTER or len(follow) >= 4:
            break
        follow.append(w.strip('.,;:()"\''))
        if w[-1] in ',;.':
            break
    follow = _undangle(follow)
    if not follow:
        # no phrase after the number (unit sits before it, as in 'magnitude 9.5'): caller builds the subject hook
        return None
    phrase = ' '.join(follow)
    head = ((qual + ' ') if qual else '') + span + ' ' + phrase
    return head[0].upper() + head[1:]


def _short(text, maxw=11):
    """Lead clause of the quote sentence; every word stays verbatim from the quote."""
    # Viral rule 1.3: a hook never explains. Cut the lead clause before "because"; the body line keeps the full quote.
    text = re.split(r'\s+because\b', text, maxsplit=1)[0]
    words = text.split()

    def _no_dangling_paren(ws):
        # Never end a slice inside an open parenthesis: the cut word would read as garbled text
        # (tsunami hook 2026-12-01 ended "...(like normal."). Drop from the dangling '(' onward;
        # the words before it stay verbatim and the sentence still ends clean.
        out, depth = [], 0
        for w in ws:
            depth += w.count('(') - w.count(')')
            if depth > 0:
                break
            out.append(w)
        return out

    def _finish(ws):
        out = _undangle(_no_dangling_paren(ws))
        return ' '.join(out if out else _no_dangling_paren(ws))

    if len(words) <= maxw:
        return _finish(words).rstrip('.')
    for i, w in enumerate(words[:maxw + 4]):
        if w.endswith((',', ';')) and i >= 4:
            return _finish(words[:i + 1]).rstrip(',;')
    return _finish(words[:maxw])


def _strip_header(text):
    """Drop a leaked wiki section marker ('=== Industrial === ...') from a claim line.
    Trimming only ever drops words; every remaining word stays verbatim."""
    return re.sub(r'^=+\s*[^=]*?=+\s*', '', text).strip()


_SPLIT_CONJ = ('while', 'when', 'which', 'because', 'but', 'and')
# pk 2026-12-05 1:26 PM picked option (b) via main: more split boundaries for over-breath composed
# lines, verbatim contiguous slices only, NO gate loosened. Prepositions and 'that' are natural
# caption/breath breaks; a slice never adds, drops or re-inflects a token, so quote support and
# digit checks are untouched. Only used when a line is over the breath limit (see _split_line).
_SPLIT_PREP = ('of', 'from', 'in', 'to', 'with', 'by', 'that', 'on', 'at', 'into')


def _split_points(words):
    """Word indices where a verbatim line may be split in two: after a top-level
    comma/semicolon, before a spoken clause connector at paren depth 0, or before an
    opening parenthesis. Never inside parentheses."""
    out, depth = [], 0
    for i, w in enumerate(words):
        if i > 0 and depth == 0 and (words[i - 1].endswith((',', ';'))
                                     or w.strip('.,();').lower() in _SPLIT_CONJ
                                     or w.strip('.,();').lower() in _SPLIT_PREP
                                     or w.startswith('(')):
            out.append(i)
        depth += w.count('(') - w.count(')')
    return out


def _split_line(text, target=13, max_frag=3, min_words=4):
    """Split a claim into its own whole SENTENCES - never inside one.

    pk 2026-12-09 via main, after run 48266617582 (Io) shipped
    'Turns out, The tidal heating produced' / 'by Io's forced orbital eccentricity ...':
    cutting a sentence at a clause or preposition boundary reads as broken speech, and no
    truth gate can see it. Whole sentences only; a claim with one long sentence stays one
    line and the readability gate decides whether the story is speakable at all.
    """
    text = _strip_header(text)
    sents = [x.strip() for x in re.split(r'(?<=[.!?])\s+', text) if x.strip()]
    if len(sents) <= 1:
        return [text]
    return sents


_ARC = ('thoughtful', 'surprised', 'curious', 'excited', 'warm')


def _quote_sentences(claim):
    """Whole sentences of a claim's own verified quotes (markup stripped)."""
    out = []
    for src in claim.get('sources', []) or []:
        qs = src.get('quotes') or ([src['quote']] if src.get('quote') else [])
        for q in qs:
            for sent in re.split(r'(?<=[.!?])\s+', _strip_header(q or '')):
                sent = sent.strip()
                if sent:
                    out.append(sent)
    return out


def _spoken_words(ls):
    return sum(len(str(l.get('text', '')).split()) for l in ls)


def _quote_body_lines(ls, research, max_lines=8, min_words=75, breath=15):
    """Add whole verified QUOTE sentences as cited body lines.

    pk 2026-12-09 via main (readability gate): claim summaries total 30-48 words, far under
    the 75-95 word band, so the old composer filled the band by cutting sentences into
    fragments - which is exactly what read as broken speech in run 48266617582. The band is
    filled now from the fact's own quoted sentences: verbatim, cited to their claim, whole.
    """
    claims = [c for c in research.get('claims', []) if c.get('text')]
    spoken = ' '.join(str(l.get('text', '')) for l in ls).lower()
    spoken_toks = set(re.findall(r"[a-z']+", spoken))
    pool = []
    for c in claims:
        for sent in _quote_sentences(c):
            if not (5 <= len(sent.split()) <= breath):
                continue
            if sent[-1] not in '.!?':
                continue
            toks = set(re.findall(r"[a-z']+", sent.lower()))
            if not toks or len(toks & spoken_toks) / len(toks) > 0.6:
                continue   # already said in other words
            pool.append((c['id'], sent))
    i = 0
    while pool and len(ls) < max_lines and _spoken_words(ls) < min_words:
        cid, sent = pool.pop(0)
        if sent.lower().strip(' .!?') in ' '.join(str(l.get('text', '')) for l in ls).lower():
            continue
        idxs = [j for j, l in enumerate(ls) if cid in (l.get('claims') or [])]
        idx = max(idxs) if idxs else len(ls) - 1
        ls = ls[:idx + 1] + [{'n': 0, 'text': sent, 'claims': [cid],
                              'emotion': _ARC[i % len(_ARC)], 'role': 'body'}] + ls[idx + 1:]
        i += 1
    return ls


def _hook_tail(hook_text, spoken):
    """The part of the hook claim the hook line does NOT speak (GLM 2026-12-05 rank 1i):
    recovered as one extra cited verbatim body line, so the reel says more of the verified
    claim without adding or repeating words."""
    i = hook_text.find(spoken) if spoken else -1
    rest = hook_text if i < 0 else (hook_text[:i] + ' ' + hook_text[i + len(spoken):])
    rest = re.sub(r'\s+', ' ', rest).strip().strip(',;').strip()
    rest = _strip_header(rest)
    return rest if len(rest.split()) >= 4 else None


def _wh_hooks(text):
    """WH-question hooks from the claim's own tokens (GLM glm10 answer 2026-12-05, relayed by
    main; pk approved question-form hooks 2026-12-05 'Go'). DEF: 'What is/are {NP}?' with NP a
    contiguous span of the claim, stopword edges stripped; ENUM: 'Which {t1} {aux} {t2}?' with
    t1, t2 exact claim tokens and t2 an -ed participle; USE: 'What is/are {NP} for?'. WHY is
    left out on GLM's caution: a why-question implies a causal claim the quotes may not state.
    Tokens are never re-inflected, so drift coverage holds by construction; the aux pick is the
    only grammar rule ('are' when the noun token ends in a plural -s, else 'is'). Candidates
    still face every downstream check (viral_rules, spoken contract, drift, uniqueness)."""
    import content_drift
    stop = content_drift.STOP
    toks = [w.strip('.,();:"\'') for w in _strip_header(text).split()]
    toks = [w for w in toks if len(w) > 1 and w.isalpha()]
    out = set()

    def _plural(w):
        return w.lower().endswith('s') and not w.lower().endswith(('ss', 'us', 'is'))

    # Quantifier lead words are not NP material ('What is Much for?'); 'some'/'any'/'each'/
    # 'most'/'more' are already on the drift STOP list, these two are not.
    _LEAD_SKIP = {'much', 'many'}

    # Common conjugated verb forms in science claims: a DEF/USE NP or ENUM noun slot containing
    # one is grammar-nonsense ('What is genes comes from the search?', diatom local 2026-12-05).
    # Bounded denylist, errs toward fewer candidates; nouns like 'glass'/'octopus' unaffected.
    _VERBISH = {'is', 'are', 'was', 'were', 'comes', 'takes', 'makes', 'builds', 'forms', 'uses',
                'gives', 'shows', 'turns', 'moves', 'grows', 'holds', 'keeps', 'means', 'seems',
                'becomes', 'produces', 'creates', 'contains', 'needs', 'gets', 'goes', 'does',
                'carries', 'finds', 'helps', 'leads', 'lives', 'starts', 'changes', 'mimics',
                'transforms', 'imitates', 'survives', 'allows', 'causes', 'tells', 'works',
                'happens', 'remains', 'stays', 'acts', 'serves', 'functions', 'consists',
                # base forms too: run 48270258750 composed 'What is Flamingos get their pink for?'
                # because 'get' was not listed while 'gets' was (pk 2026-12-09, broken grammar).
                'get', 'come', 'take', 'make', 'build', 'form', 'use', 'give', 'show', 'turn',
                'move', 'grow', 'hold', 'keep', 'mean', 'seem', 'become', 'produce', 'create',
                'contain', 'need', 'go', 'do', 'carry', 'find', 'help', 'lead', 'live', 'start',
                'change', 'mimic', 'transform', 'imitate', 'survive', 'allow', 'cause', 'tell',
                'work', 'happen', 'remain', 'stay', 'act', 'serve', 'function', 'consist',
                'deposits', 'absorbs', 'releases', 'stores', 'generates', 'converts', 'rotates'}

    def _aux(words):
        # English NP head: the first content word before an 'of'-phrase, else the last token.
        head = words[0] if 'of' in [w.lower() for w in words[1:]] else words[-1]
        return 'are' if _plural(head) else 'is'

    # A noun phrase never spans a preposition or clause glue: run 48270258750 composed
    # 'What is pink color from the food?' because the span ran through 'from'.
    _PREP = {'from', 'of', 'in', 'with', 'for', 'to', 'by', 'at', 'on', 'into', 'about',
             'that', 'which', 'when', 'while', 'because', 'but', 'and', 'or', 'than', 'as',
             'their', 'its', 'his', 'her', 'your', 'our'}

    def _np_spans():
        spans = set()
        for i in range(len(toks)):
            for j in range(i + 1, min(len(toks), i + 6) + 1):
                span = toks[i:j]
                while span and span[0].lower() in stop:
                    span = span[1:]
                while span and span[-1].lower() in stop:
                    span = span[:-1]
                if span and any(len(w) >= 4 for w in span) and not any(w.lower() in _VERBISH or w.lower() in _PREP for w in span):
                    spans.add(' '.join(span))
        return spans

    def _keep(h):
        return 2 <= len(h.split()) <= 7 and len(h) <= 48

    for np in _np_spans():
        words = np.split()
        if words[0].lower() in _LEAD_SKIP:
            continue
        aux = _aux(words)
        if len(words) <= 5:
            out.add('What %s %s?' % (aux, np))
        # USE ('What is/are X for?') only when the NP's last token cannot be a 3rd-person verb:
        # plural-looking endings are skipped (glass/octopus stay fine, transforms/diatoms drop).
        # 'What are together the octopus transforms for?' (mimic run 47495301001) passed every
        # code check as grammar-nonsense; lost plural-noun USEs are covered by DEF.
        if len(words) <= 4 and not _plural(words[-1]):
            out.add('What %s %s for?' % (aux, np))
    # Auxiliaries and clause glue the drift STOP list does not carry: never noun-slot material.
    _NOUN_SKIP = {'among', 'been', 'being', 'have', 'has', 'had', 'would', 'could', 'should',
                  'shall', 'will', 'may', 'might', 'must', 'cannot'} | _LEAD_SKIP
    ed = [w for w in toks if len(w) >= 4 and w.lower().endswith('ed')
          and w.lower() not in stop and w.lower() not in _NOUN_SKIP]
    nouns = [w for w in toks if len(w) >= 4 and w.lower() not in stop
             and not w.lower().endswith('ed') and w.lower() not in _NOUN_SKIP and w.lower() not in _VERBISH]
    for t1 in nouns:
        for t2 in ed:
            if t1.lower() != t2.lower():
                out.add('Which %s %s %s?' % (t1, 'are' if _plural(t1) else 'is', t2))
    low = [w.lower() for w in toks]
    # WHAT-HAPPENS (rediumvex/viral-hooks-skill formula 004 generalized, MIT, pk 'and everything
    # from it' 2026-12-05 1:16 PM via main): 'What happens {when-clause}?' for claims that carry
    # their own when-clause, so the main clause the claim states is the answer (payoff checkable).
    # Glue is wh-words only, same rule as the approved WH templates; clause tokens verbatim, in
    # order, cut at the clause's own comma (raw words keep it; the stripped toks do not).
    raw = _strip_header(text).split()
    for i, w in enumerate(raw):
        if w.strip('.,();').lower() == 'when':
            clause = []
            for t in raw[i + 1:]:
                if t.endswith((',', ';')):
                    clause.append(t.rstrip(',;'))
                    break
                if t.strip('.,();').lower() in _SPLIT_CONJ:
                    break
                clause.append(t)
            clause = [c.strip('.,();') for c in clause]
            while clause and (not clause[-1] or clause[-1].lower() in stop):
                clause = clause[:-1]
            if 2 <= len(clause) <= 7 and any(len(x) >= 4 for x in clause) and not any(x.isdigit() for x in clause):
                out.add('What happens when %s?' % ' '.join(clause))
            break
    # WHY-Investigator (hook-master-skill 'Investigator' format, MIT, pk 'yes hook master'
    # 2026-12-05 1:06 PM via main): 'Why {is/are} {subj} {rest}?' reusing the claim's own aux,
    # subject and predicate tokens in their own order. GLM's glm10 caution (a why-question
    # implies a causal claim the quotes may not state) is honored: the candidate exists ONLY
    # when the claim itself carries a causal marker (because / so that), so the answer sits in
    # a cited body line and the PAYOFF anchor is checkable.
    causal = [j for j, w in enumerate(low) if w == 'because' or (w == 'so' and j + 1 < len(low) and low[j + 1] == 'that')]
    if causal:
        j = causal[0]
        for i, w in enumerate(low):
            if w in ('is', 'are') and 0 < i < j:
                subj = toks[max(0, i - 4):i]
                while subj and subj[0].lower() in stop:
                    subj = subj[1:]
                rest = toks[i + 1:j][:6]
                while rest and rest[-1].lower() in stop:
                    rest = rest[:-1]
                if subj and rest and any(len(x) >= 4 for x in subj) and any(len(x) >= 4 for x in rest):
                    out.add('Why %s %s %s?' % (w, ' '.join(subj), ' '.join(rest)))
    return sorted(h for h in out if _keep(h))


def _card_spec(claims):
    """Grounded beats card for composed reels (GLM 2026-12-05 gate prediction, pk 'ask glm').
    The writer designs a card; the composer returned none, and validate_spec(None) is an error
    that reaches the validator and kills the run AFTER every earlier gate has passed (the bank
    entries carry no 'visual' to fall back to). Built from claim words only, no digits anywhere
    (the validator allows only numbers the cited claims carry); card_spec.validate_spec still
    checks every field, so nothing here is trusted blindly."""
    def _clean(text):
        return [w.strip('.,') for w in text.split()
                if not re.search(r'\d', w) and not re.search(r'[();\u2014\u2013<>{}]', w) and len(w.strip('.,')) > 1]
    hook_c = max(claims, key=_score)
    tw = _clean(hook_c['text'])
    if len(tw) < 2:
        tw = [w for w in hook_c['text'].split() if w.strip('.,')][:2] or ['Science', 'reel']
    tw = tw[:4]
    mark = max(range(len(tw)), key=lambda i: len(tw[i]))   # red-mark the meatiest word
    tw[mark] = '[[' + tw[mark] + ']]'
    icons = ['magnifying-glass', 'star', 'check-circle']
    rows = []
    for i, c in enumerate(claims[:3]):
        ws = _clean(c['text'])
        if not ws:
            continue
        left = ' '.join(ws[:3])
        right = ' '.join(ws[3:5])
        while len(left) + len(right) > 33 and right:
            right = ' '.join(right.split()[:-1])
        while len(left) + len(right) > 33 and len(left.split()) > 1:
            left = ' '.join(left.split()[:-1])
        rows.append({'icon': icons[i % len(icons)], 'left': left, 'right': right,
                     'badge': '', 'badge_icon': 'lightning', 'claims': [c['id']]})
    return {'template': 'beats', 'title': ' '.join(tw), 'tag_icon': 'lightbulb',
            'kicker': 'Science fact', 'rows': rows,
            'stamp': 'Worth knowing', 'stamp_claims': [hook_c['id']]}


def compose(research, max_body=5):
    claims = research['claims']
    import content_drift
    import spoken_contract
    # GLM 2026-12-05 prediction 2: the hook scorer must reach 7/10 and composed hooks skew dry,
    # so try the two strongest claims as hook-claim instead of only the top one. The scorer's
    # bar is unchanged; more raw material reaches it.
    ordered = sorted(claims, key=_score, reverse=True)   # stable: ties keep ledger order

    def _for_hook(hook):
        num = _num_span(hook['text'])
        # Lever 3: most conversational cited claims first (stable: ties keep ledger order).
        body = sorted((c for c in claims if c['id'] != hook['id']),
                      key=lambda c: _convo_score(c['text']), reverse=True)[:max_body]
        short = _short(hook['text'])
        short7 = _short(hook['text'], maxw=7)  # contract-max opening (2-7 words, one sentence)
        # Candidates are (hook text, speak the hook claim in body too, the claim-derived words the
        # hook line speaks) - the third lets the tuning step recover the unspoken tail verbatim.
        candidates = []
        nh = _number_hook(hook['text']) if num else None
        # pk 2026-12-09 via main: the question templates produced ungrammatical hooks on the
        # composed path ('What is Flamingos get their pink for?', 'What is food they eat for?').
        # The claim's own lead clause as a statement is a complete sentence by construction, so
        # it is tried FIRST; the approved question forms stay as fallbacks.
        candidates += [('%s.' % short7, False, short7), ('%s.' % short7, True, short7)]
        if nh:
            # NUMBER-FIRST hook: "About 1,350 potentially active volcanoes. How about that?"
            # qualifier + number + the quote's own following words; nothing added but the glue.
            candidates += [('%s. How about that?' % nh, False, nh), ('%s. How about that?' % nh, True, nh)]
        elif num:
            # number sits after its subject ("The largest recorded quake was a magnitude 9.5"): unit word + number, then
            # the subject words before it, all verbatim. A subject that is only glue ("There are") falls back to the lead clause.
            words = hook['text'].split()
            idx = next(i for i, w in enumerate(words) if num in w)
            subject = ' '.join(words[:idx])
            while subject and subject.split()[-1].strip('.,()').lower() in _STOP_AFTER | {'about'}:
                subject = ' '.join(subject.split()[:-1])
            unit = ''
            if idx >= 1:
                prev = words[idx - 1].strip('.,()"\'')
                if prev.isalpha() and len(prev) >= 4 and prev.lower() not in _STOP_AFTER | {q.split()[-1] for q in QUALIFIERS}:
                    unit = prev.capitalize() + ' '
                    if subject.split() and subject.split()[-1].strip('.,()"\'').lower() == prev.lower():
                        subject = ' '.join(subject.split()[:-1])
                        while subject and subject.split()[-1].strip('.,()').lower() in _STOP_AFTER:
                            subject = ' '.join(subject.split()[:-1])
            if len(subject.split()) < 2 or subject.split()[0].lower() in ('there', 'it', 'they', 'this', 'these'):
                subject = short
            legacy = '%s%s. %s. How about that?' % (unit, num, subject)
            candidates += [(legacy, False, None), (legacy, True, None)]
        # ECHO-QUESTION hook: the same lead clause as a question (pk 2026-12-05 'Go', via main).
        # Question glue words are on the drift STOP list, the contract itself prefers a short
        # topic question, and the scorer's 7/10 bar is untouched. Listed before the statement
        # form so it wins word-count ties (same body, same words, curiosity shape).
        candidates += [('%s?' % short7, False, short7), ('%s?' % short7, True, short7)]
        # WH-QUESTION hooks (GLM glm10, DEF/ENUM/USE templates; WHY left out): a genuinely
        # different shape for the one rotation slot. Same claim tokens, never re-inflected;
        # spoken=None so the hook claim's full text lands as the tail body line, which is
        # where the words for the 30s floor come from on thin facts.
        # Rank WH candidates by topic-word overlap before the alphabetical fallthrough: the
        # composer takes the FIRST passing candidate, and a specialized question that names no
        # topic word scores ~4/10 (diatom local 2026-12-05: 'What is mechanism of silica uptake
        # for?' beat 'What are diatom genes?' alphabetically). Comparison strips a trailing -s
        # on both sides so 'diatom' matches 'Diatoms'.
        _tw = {w.strip('.,();').lower().rstrip('s') for w in research.get('topic', '').split()
               if len(w.strip('.,();')) >= 4}
        def _wh_rank(h):
            toks = {w.strip('.,();?').lower().rstrip('s') for w in h.split()}
            return (-len(_tw & toks), len(h.split()), h)
        for wh in sorted(_wh_hooks(hook['text']), key=_wh_rank):
            candidates += [(wh, False, None), (wh, True, None)]
        # STATEMENT hook from the claim's own lead clause (pk 2026-12-05 GLM rank 1 build): the
        # question form 'How about this? <clause>.' can never pass the spoken contract (2 sentences,
        # usually over 7 words); the bare clause can. Quote words only, nothing added.
        # (statement hook candidates are tried first, above)
        candidates += [('How about this? %s.' % short, False, short), ('How about this? %s.' % short, True, short)]   # QUESTION hook from stopwords + quote words only
        ARC = ('thoughtful', 'surprised', 'curious', 'excited', 'warm')   # delivery arc: flat all-neutral body read like a document

        def build(text, with_hook_claim=False):
            # run 48266617582 (Io, 2026-12-09): the Wikipedia section marker reached the HOOK
            # ('==== Volcanism ==== The tidal heating produced?') because _strip_header ran on body
            # lines only, and the caption copies the hook - so it would have been posted too.
            ls = [{'n': 1, 'text': _strip_header(text), 'claims': [hook['id']], 'emotion': 'surprised' if num else 'curious', 'role': 'hook'}]
            for i, c in enumerate([hook] + body if with_hook_claim else body):
                ls.append({'n': 0, 'text': c['text'].rstrip('.') + '.',
                           'claims': [c['id']], 'emotion': ARC[i % len(ARC)], 'role': 'body'})
                if i == 1 and len(body) >= 3:
                    # Mid-reel re-hook (sheet 4.3): fixed, uncited, carries no fact by construction.
                    ls.append({'n': 0, 'text': REHOOK, 'claims': [], 'emotion': 'curious', 'role': 'rehook'})
            return ls
        # First hook candidate that keeps every topic word alive (a hook built from the claim that carries the
        # topic words would otherwise take them out of the script).
        def _hook_ok(text):
            # Candidate must also pass the repo's own hook rules (viral_rules.hook_errors, the same
            # check writer-check enforces later) AND the spoken contract's opening rules (2-7 words,
            # one sentence, <=48 chars, no digits); otherwise the composer would knowingly pick a hook
            # the run then rejects (india-plate-collision 2026-12-02: 16-word legacy hook, valid
            # question hook sat unused; mimic-octopus 2026-12-05: 9-word 2-sentence question hook).
            try:
                import viral_rules
                if viral_rules.hook_errors(text):
                    return False
            except Exception as e:
                print('fact_composer: hook validator unavailable (%s: %s); writer-check still enforces downstream'
                      % (type(e).__name__, str(e)[:160]), flush=True)
            try:
                if spoken_contract.check([{'n': 1, 'text': text, 'claims': [],
                                           'emotion': 'curious', 'role': 'hook'}], long_form=False):
                    return False
            except Exception as e:
                print('fact_composer: spoken-contract check unavailable for the hook (%s: %s); writer-check still enforces downstream'
                      % (type(e).__name__, str(e)[:160]), flush=True)
            return True

        def _tune(ls, also, spoken):
            # GLM 2026-12-05 rank 1, pk 'yes 1': reach the long-form contract with OWNED verbatim
            # words only. (i) recover the hook claim's unspoken tail as an extra cited body line;
            # (ii) split long claim lines at clause boundaries (adds lines, never words); rehook
            # once the body has 3+ spoken lines. Nothing here adds, reorders or rewrites a word.
            # every role, not only body: a heading is never speakable (run 48266617582)
            ls = [dict(l, text=_strip_header(l['text'])) for l in ls]
            # whole verified quote sentences fill the word band (readability gate, pk 2026-12-09)
            ls = _quote_body_lines(ls, research)
            if not also:
                tail = _hook_tail(hook['text'], spoken)
                # pk 2026-12-09 readability gate: a hook tail is a MID-SENTENCE remainder by
                # construction ('by Io's forced orbital eccentricity ...'), so it is only
                # spoken when it happens to begin a sentence.
                if tail and tail[:1].isupper():
                    ls.insert(1, {'n': 0, 'text': tail, 'claims': [hook['id']],
                                  'emotion': 'surprised', 'role': 'body'})
            # The fixed signoff is appended by compose() after this step: aim for 7-9 lines here
            # so the final script lands inside the contract's 8-10.
            while len(ls) < 7 and len(ls) < 9:
                cand_idx = [i for i, l in enumerate(ls)
                            if l.get('role') == 'body' and len(l['text'].split()) > 13
                            and len(_split_line(l['text'], max_frag=2)) > 1]
                if not cand_idx:
                    break
                i = max(cand_idx, key=lambda j: len(ls[j]['text'].split()))
                frags = _split_line(ls[i]['text'], max_frag=2)
                ls = ls[:i] + [dict(ls[i], text=f) for f in frags] + ls[i + 1:]
            # Breath limit applies to EVERY body line, not only when short on lines (diatom local
            # run 2026-12-05: a 20-word line in an 8-line script never got split and died in the
            # humanizer). Split only while the script stays under 9 lines (signoff lands at <=10).
            for i, l in enumerate(list(ls)):
                if l.get('role') == 'body' and len(l['text'].split()) > 15 and len(ls) < 9:
                    frags = _split_line(l['text'])
                    if len(frags) > 1 and all(len(f.split()) <= 15 for f in frags):
                        ls = ls[:ls.index(l)] + [dict(l, text=f) for f in frags] + ls[ls.index(l) + 1:]
            # Word ceiling: the contract's 75-95 words count every spoken line incl. re-hook (6w)
            # and sign-off (7w). A richer ledger (second-pass claim recall 2026-12-05) can push the
            # script over 95 (diatom local: 99). Drop trailing body lines - whole claims, never
            # partial words - until inside the band. Never below 3 body lines.
            def _words():
                return sum(len(l['text'].split()) for l in ls) + 6 + 7
            while _words() > 95 and sum(1 for l in ls if l.get('role') == 'body') > 3:
                last = max(i for i, l in enumerate(ls) if l.get('role') == 'body')
                ls = ls[:last] + ls[last + 1:]
            # An unsplittable over-breath line that keeps the script out of contract is dropped the
            # same way (its claim simply goes unspoken, evidence untouched).
            while any(l.get('role') == 'body' and len(l['text'].split()) > 15 for l in ls) \
                    and sum(1 for l in ls if l.get('role') == 'body') > 3:
                last = max(i for i, l in enumerate(ls) if l.get('role') == 'body' and len(l['text'].split()) > 15)
                ls = ls[:last] + ls[last + 1:]
            # Lever 4 (GLM 2026-12-05, pk via main): spoken rhythm needs a MIX of line
            # lengths - punch lines of 4-7 words beside one or two 10-13 word lines, all
            # inside the 15-word breath limit. Verbatim splits only, at clause boundaries
            # (_split_line, target 7): adds lines, never words, so quote support, digits
            # and the word band are untouched. Never takes the last 10-13 word line apart,
            # and stops at 8 lines: the re-hook and sign-off land after, at <=10 total.
            guard = 0
            while guard < 4 and len(ls) < 8:
                guard += 1
                lens = [len(l['text'].split()) for l in ls if l.get('role') == 'body']
                if sum(1 for w in lens if 4 <= w <= 7) >= 2:
                    break
                longs = sum(1 for w in lens if 10 <= w <= 13)
                cand = [i for i, l in enumerate(ls)
                        if l.get('role') == 'body' and len(l['text'].split()) >= 9
                        and not (10 <= len(l['text'].split()) <= 13 and longs <= 1)
                        and len(_split_line(l['text'], target=7, max_frag=2)) > 1]
                if not cand:
                    break
                i = max(cand, key=lambda j: len(ls[j]['text'].split()))
                frags = _split_line(ls[i]['text'], target=7, max_frag=2)
                if not any(4 <= len(f.split()) <= 7 for f in frags):
                    break
                ls = ls[:i] + [dict(ls[i], text=f) for f in frags] + ls[i + 1:]
            # Re-hook placement is judged on the FINAL line count (contract: 30-70% through).
            # The splits above add lines AFTER an already-placed re-hook and pushed it to 75%
            # (diatom local run 2026-12-05). Re-place it at the middle body line, whatever
            # build() did earlier. Uncited fixed text, carries no fact by construction.
            ls = [l for l in ls if l.get('role') != 'rehook']
            if len([l for l in ls if l.get('role') == 'body']) >= 3:
                pos = _rehook_pos(ls, len(ls) + 1)   # +1: compose() appends the fixed sign-off
                ls.insert(pos, {'n': 0, 'text': REHOOK, 'claims': [],
                                'emotion': 'curious', 'role': 'rehook'})
            return ls

        passing = []
        topic_fit = None
        unique_fit = None   # first candidate whose hook phrase is spoken exactly once, whatever else failed
        import readability as _rd   # fail-closed hook grammar: template questions that are not real questions never enter
        candidates = [c for c in candidates if not _rd.hook_errors(c[0])] or candidates[-1:]
        for cand, also, spoken in candidates:
            ls = _tune(build(cand, also), also, spoken)
            if [w for w in content_drift.check_topic(research.get('topic', ''), ls) if w not in SAFE_TOPIC_QUESTIONS]:
                continue
            if topic_fit is None:
                topic_fit = ls
            # Judge the contract on the FINAL shape: the fixed signoff is appended after selection.
            final = ls + [{'n': 0, 'text': SIGNOFF, 'claims': [], 'emotion': 'curious', 'role': 'takeaway'}]
            try:
                import viral_rules
                viral = viral_rules.script_errors(final)
            except Exception:
                viral = []
            # The kinetic opener needs the hook's exact token sequence EXACTLY once in the
            # spoken stream (engine/auto_typography: 'missing or ambiguous exact aligned-word
            # timing'; mimic run 47488279001 died there when an also=True body line re-spoke
            # the hook clause).
            ht = _tokens(ls[0]['text']) if ls else []
            flat = [t for l in final for t in _tokens(l['text'])]
            unique = bool(ht) and sum(1 for i in range(len(flat) - len(ht) + 1) if flat[i:i + len(ht)] == ht) == 1
            if unique and unique_fit is None:
                # run 48423792547: nothing passed, last_resort returned a script whose line 2 repeated
                # the hook verbatim, and the run died after the voice was made. Keep the uniqueness
                # as the floor for the best-effort script too.
                unique_fit = ls
            if unique and _hook_ok(ls[0]['text'] if ls else '') and not spoken_contract.check(final, long_form=True) and not viral:
                passing.append(ls)
        # No candidate passes every pre-voice check: keep today's best-effort behavior and let
        # the downstream contract check enforce, exactly as before this change.
        last_resort = unique_fit or topic_fit
        if last_resort is None:
            last_resort = _tune(build(*candidates[-1][:2]), candidates[-1][1], candidates[-1][2])
        return passing, last_resort

    passing, last_resort = [], None
    for hook in ordered[:2]:
        p, lr = _for_hook(hook)
        passing += p
        if last_resort is None:
            last_resort = lr
    alternates = []
    if passing:
        words_of = lambda ls: sum(len(l['text'].split()) for l in ls)
        inband = [ls for ls in passing if 82 <= words_of(ls) <= 92]
        # The contract is checked AGAIN on the humanized lines, and the humanizer may legally
        # trim a word or two per accepted rewrite (mimic-octopus 2026-12-05 run 47485552759: a
        # script at exactly the 75-word floor died at 73 post-humanizer). GLM 2026-12-05
        # prediction 4: prefer 82-92 words so the post-humanizer check and the 30s duration
        # both keep margin; outside the band the wordiest passing candidate wins. Words come
        # only from claims, so more words never means looser evidence.
        lines = max(inband or passing, key=words_of)
        # Hook rotation feed (GLM 2026-12-05): the other passing candidates, best first, as
        # COMPLETE scripts (signoff appended, renumbered) so brain can swap once if the hook
        # scores under the validator's untouched 7/10 bar.
        ranked = sorted(passing, key=lambda ls: (0 if 82 <= words_of(ls) <= 92 else 1, -words_of(ls)))
        chosen_hook = _tokens(ranked[0][0]['text'])
        diverse = [ls for ls in ranked[1:] if _tokens(ls[0]['text']) != chosen_hook]   # a same-hook re-score wastes the one retry
        for ls in diverse[:3]:
            alt = [dict(l) for l in ls] + [{'n': 0, 'text': SIGNOFF, 'claims': [], 'emotion': 'curious', 'role': 'takeaway'}]
            for i, l in enumerate(alt, 1):
                l['n'] = i
            alternates.append(alt)
    else:
        lines = last_resort

    # Topic coverage: the drift topic check requires every topic word somewhere in the
    # script. Words already covered by cited quote lines are fine. A word no quote
    # supports must be a bare intensifier (ever/never/really), which an uncited QUESTION
    # may carry; anything factual (numbers, nouns) means the pack topic outruns its
    # evidence: fail loudly instead of smuggling it into an exempt line.
    import content_drift
    missing = content_drift.check_topic(research.get('topic', ''), lines)
    if missing:
        questions = [SAFE_TOPIC_QUESTIONS[w] for w in missing if w in SAFE_TOPIC_QUESTIONS]
        unsupported = [w for w in missing if w not in SAFE_TOPIC_QUESTIONS]
        if unsupported:
            raise SystemExit('Composer: topic words unsupported by any quote, fix the fact pack topic or its sources: ' + ', '.join(unsupported))
        lines.append({'n': 0, 'text': ' '.join(questions), 'claims': [],
                      'emotion': 'curious', 'role': 'takeaway'})
    # Fixed reaction line (GLM glm10 Decision 1): OFF unless the workflow sets KB_FIXED_LINES=1.
    # One approved library phrase, uncited, role 'fixed', after the second body line (never the
    # opening, never adjacent to the re-hook or the sign-off), only when the script sits below
    # the 82-word preference band and the 8-10 line contract still holds after inserting.
    if os.environ.get('KB_FIXED_LINES') == '1':
        words = sum(len(l['text'].split()) for l in lines)
        bodies = [i for i, l in enumerate(lines) if l.get('role') == 'body']
        if words < 82 and len(bodies) >= 3 and len(lines) + 2 <= 10:
            pos = bodies[1] + 1
            if pos < len(lines) and lines[pos].get('role') == 'rehook':
                pos = bodies[2] + 1
            if pos < len(lines) and lines[pos].get('role') not in ('rehook',):
                phrase = FIXED_LIBRARY[zlib.crc32(research.get('topic', '').encode()) % len(FIXED_LIBRARY)]
                lines.insert(pos, {'n': 0, 'text': phrase, 'claims': [], 'emotion': 'curious', 'role': 'fixed'})
    # Fixed sign-off, word for word, always last, uncited (sheet 4.7 + pk's standing
    # CTA rule 2026-11-27). It asserts nothing, so a topic claim can never enter the
    # script uncited (regression guard, main 2026-11-29).
    lines.append({'n': 0, 'text': SIGNOFF, 'claims': [], 'emotion': 'curious', 'role': 'takeaway'})
    for i, l in enumerate(lines, 1):
        l['n'] = i
    return {'lines': lines, 'pronunciations': {}, 'card': _card_spec(claims), 'alternates': alternates}


def _selftest():
    """Regression (main 2026-11-29): unsupported topic content must never enter a script."""
    import copy
    base = {'topic': 'The largest quake ever recorded',
            'claims': [
                {'id': 'c1', 'text': 'The largest recorded quake was a magnitude 9.5 in Chile.',
                 'sources': [{'quote': 'The largest recorded quake was a magnitude 9.5 in Chile.'}]},
                {'id': 'c2', 'text': 'About 500 quakes happen each year.',
                 'sources': [{'quote': 'About 500 quakes happen each year.'}]}]}
    s = compose(copy.deepcopy(base))
    import content_drift
    assert not content_drift.check_lines(s['lines'], base['claims']), 'drift in supported fixture'
    assert not content_drift.check_topic(base['topic'], s['lines']), 'topic uncovered in supported fixture'
    for bad in ('The largest 9.9 quake ever recorded', 'The largest volcano quake ever recorded'):
        b = copy.deepcopy(base); b['topic'] = bad
        try:
            compose(b)
        except SystemExit:
            pass
        else:
            raise AssertionError('unsupported topic passed: ' + bad)
    # numbers in the script must come from quotes only
    for l in s['lines']:
        if l['claims']:
            from source_quotes import claim_quotes
            pool = ' '.join(c['text'] + ' ' + ' '.join(claim_quotes(c)) for c in base['claims'] if c['id'] in l['claims'])
            import re
            for n in re.findall(r'\d+(?:\.\d+)?', l['text']):
                assert n in pool, 'unsourced number in line %s' % l['n']
    # hook picker (pk 2026-11-29): headline number over date/year, never a glue-only fragment, any story type
    def Q(i, x): return {'id': i, 'text': x, 'sources': [{'quote': x}]}
    s2 = compose({'topic': 'The bridge carries traffic', 'claims': [
        Q('c1', 'The bridge opened to traffic on June 3, 2009, after six years of work.'),
        Q('c2', 'It carries up to 80,000 vehicles every day.'), Q('c3', 'The main span is the longest in the region.')]})
    assert s2['lines'][0]['text'].startswith('Up to 80,000'), s2['lines'][0]['text']
    s3 = compose({'topic': 'The museum reopened', 'claims': [
        Q('c1', 'The museum reopened after a long renovation.'), Q('c2', 'Visitors can now see the restored east wing.')]})
    # Echo-question hooks (pk 'Go' 2026-12-05) are listed before the 'How about this?' form and
    # win the word-count tie, so the lead clause as a question is the expected winner here.
    assert s3['lines'][0]['text'].startswith('The museum reopened'), s3['lines'][0]['text']
    assert _num_span('It was June 15, 1991, in 1978.') is None
    print('fact_composer selftest OK')


if __name__ == '__main__':
    _selftest()
