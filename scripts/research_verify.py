"""Daily researcher, step 3: build a candidate fact for one Wikipedia title, in code.

Claims are Wikipedia sentences chosen by code (they contain a number, lead region). Quotes are exact
sentences sliced from fetched pages (verbatim by construction). A second source is kept for a claim only when
  (1) ENTITY ANCHOR: the article subject (all content words of the title) appears in the sliced sentence,
  (2) UNIT-LEVEL NUMBERS: every (number, unit) pair of the claim appears in the sentence (not bare digits),
  (3) enough shared content words, and
  (4) CIRCULARITY GUARD: the page is not a copy of the Wikipedia article (long verbatim run shared with it)
      and the sentence does not repeat the Wikipedia sentence.
The model is not used. Results go through the SAME gates as model-proposed facts; nothing is loosened.
Every fetch failure is counted by cause in STATS (429, 403, 404, 5xx, network, empty, short, mirror).
"""
import re, time, collections, urllib.parse, urllib.error
import discover_facts as df
import verbatim_support as vs

SPLIT = re.compile(r'(?<=[.!?])\s+(?=[A-Z"\u201c(])')   # split only before a capital: keeps 1,123 km / 1.48 g/cm3 intact
NUM_UNIT = re.compile(r'(\d[\d,]*(?:\.\d+)?)\s*(%|percent|[A-Za-z]+)?')
STATS = collections.Counter()
MIRROR_RUN = 25      # tokens in a row shared verbatim with the Wikipedia article => page is a copy
COPY_RUN = 14        # tokens in a row shared with the claim sentence => sentence copied Wikipedia
UNIT_ALIAS = {'metres': 'm', 'meters': 'm', 'metre': 'm', 'meter': 'm', 'kilometres': 'km', 'kilometers': 'km',
              'kilometre': 'km', 'kilometer': 'km', 'percent': '%', 'kilograms': 'kg', 'kilogram': 'kg',
              'years': 'year', 'miles': 'mile', 'feet': 'ft', 'foot': 'ft', 'tonnes': 'tonne', 'tons': 'ton'}
SKIP_UNIT = {'and', 'or', 'to', 'the', 'a', 'in', 'of', 'was', 'is', 'as', 'at', 'by', 'for', 'on', 'it', 'that',
             'which', 'with', 'from', 'but', 'than', 'are', 'has', 'have', 'their', 'its', 'these', 'those', 'while'}


def slug(title):
    s = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:30].strip('-')
    return s if len(s) >= 3 else (s + '-fact')


def sentences(text, lo=40, hi=220):
    return [x.strip() for x in SPLIT.split(text or '') if lo <= len(x.strip()) <= hi]


def title_ok(title, wiki_text):
    """(a) real-entity filter: no bracketed disambiguators or list/media pages; lead says 'X is/was a/an/the ...'."""
    if re.search(r'\b(emoji|novel|film|song|album|list|physiology|history|timeline|in popular culture)\b', title, re.I) or title.startswith(('List of', 'Glossary')):
        return False
    lead = (SPLIT.split(wiki_text[:600]) or [''])[0]
    return bool(re.search(r'\b(is|are|was|were)\s+(a|an|the|one|any)\b', lead))


def ranked_quotes(text, claim, title, k=2):
    """(c) whole page, not the top sliced few: every sentence, ranked by content overlap with the claim, kept only if it
    passes the support checks. Anchor may come from the previous sentence (b). Quotes are exact page substrings."""
    want = df.topic_words(claim) - df.GENERIC
    sents = sentences(text)
    scored = []
    for i, q in enumerate(sents):
        ov = len((df.topic_words(q) - df.GENERIC) & want)
        if ov >= 3:
            scored.append((ov, i, q))
    scored.sort(key=lambda x: -x[0])
    out = []
    for ov, i, q in scored[:40]:
        ctx = (sents[i - 1] + ' ' if i else '') + q
        if supports(claim, q, title, ctx=ctx) and not copies_wikipedia(None, claim=claim, quote=q):
            out.append(q)
        if len(out) >= k:
            break
    return out


def num_units(s):
    """Set of (number, unit) pairs, e.g. {('30','m'), ('180','kg')}. Unit '' when none follows."""
    out = set()
    for n, u in NUM_UNIT.findall(s or ''):
        n = n.replace(',', '').rstrip('.')
        u = (u or '').lower()
        u = '' if u in SKIP_UNIT else UNIT_ALIAS.get(u, u)
        if n:
            out.add((n, u))
    return out


def numbers_match(claim, quote):
    """Every (number, unit) pair of the claim is in the quote. A claim pair without a unit matches by number only."""
    qp = num_units(quote)
    qn = {n for n, _ in qp}
    for n, u in num_units(claim):
        if u:
            if (n, u) not in qp:
                return False
        elif n not in qn:
            return False
    return True


def subject_words(title):
    w = df.topic_words(re.sub(r'\(.*?\)', '', title)) - df.GENERIC
    return w


def anchored(title, quote):
    stem = lambda ws: {w[:-1] if w.endswith('s') and len(w) > 4 else w for w in ws}   # whale / whales
    sw = stem(subject_words(title))
    return bool(sw) and sw <= stem(df.topic_words(quote))


def copies_wikipedia(wiki_text, ext_text=None, claim=None, quote=None):
    if claim and quote:
        return bool(vs._pair_spans(vs.tokens(claim), vs.tokens(quote), COPY_RUN))
    return bool(vs._pair_spans(vs.tokens(wiki_text), vs.tokens(ext_text), MIRROR_RUN))


_CLAUSE_CUT = re.compile(
    r',\s*(?:which|who|whose|whom|where|when|although|though|while|because|since|despite|after|before|unless|until)\b'
    r'|;\s*|\s+[\u2013\u2014]\s+|,\s*(?=[a-z][a-z]+ing\b)')


def atomize_claim(sentence):
    """Atomic claim core (GLM audit 2026-12-09 E3, pk-approved 2026-12-09 'if it works do it'):
    subject + numbers + verb, with relative/subordinate clauses and participial tails dropped,
    so two independent sources can each state the claim in order (the ordered-paraphrase gate is
    untouched - the CLAIM is what the researcher chooses to assert). Falls back to the full
    sentence when the core would lose the numbers or shrink below 5 words."""
    s = sentence.strip()
    head = _CLAUSE_CUT.split(s, maxsplit=1)[0].strip().rstrip(',')
    if re.search(r'\d', head) and len(head.split()) >= 5:
        if not head.endswith(('.', '!', '?')):
            head += '.'
        return head[0].upper() + head[1:]
    return s


def claim_sentences(wiki_text, k=3):
    out = []
    for s in sentences(wiki_text[:4000]):
        if re.search(r'\d', s) and '[' not in s and '(' not in s and not re.search(r'\b(19|20)\d\d\b.*\b(19|20)\d\d\b', s):
            out.append(atomize_claim(s))
    return out[:k]


def supports(claim, quote, title, min_overlap=3, ctx=None):
    if not anchored(title, ctx or quote):
        STATS['reject_no_entity_anchor'] += 1
        return False
    if not numbers_match(claim, quote):
        STATS['reject_number_unit_mismatch'] += 1
        return False
    w = (df.topic_words(claim) - df.GENERIC) & (df.topic_words(quote) - df.GENERIC)
    if len(w) < min_overlap:
        STATS['reject_low_word_overlap'] += 1
        return False
    return True


def classify(e):
    if isinstance(e, urllib.error.HTTPError):
        return 'fetch_http_%d' % e.code if e.code in (403, 404, 429) else ('fetch_http_5xx' if e.code >= 500 else 'fetch_http_other')
    if isinstance(e, (urllib.error.URLError, OSError, TimeoutError)):
        return 'fetch_network'
    return 'fetch_error_' + type(e).__name__


def build_candidate_wiki_first(title, lane, fetch=None, extlinks=None, max_ext=3, pause=0.4):
    """Returns (candidate or None, reject_reason). fetch(url)->text, extlinks(title)->[urls] injectable."""
    fetch = fetch or df.fetch
    extlinks = extlinks or (lambda t: df.wiki_extlinks(t, limit=max_ext) or df.wiki_extlinks(t, domains=None, limit=max_ext))   # preferred bot-friendly domains first, then any non-blocklisted https reference
    wurl = df.wiki_url(title)
    try:
        wtext = fetch(wurl)
    except Exception as e:
        STATS[classify(e)] += 1
        return None, 'wiki fetch failed'
    if not title_ok(title, wtext):
        STATS['title_not_a_real_entity'] += 1
        return None, 'title filtered (not a plain entity page)'
    if len(wtext) < 800:
        STATS['wiki_too_short'] += 1
        return None, 'wiki article too short'
    claims_text = claim_sentences(wtext)
    if not claims_text:
        return None, 'no numeric lead sentence'
    ext_pages = {}
    try:
        links = extlinks(title)[:max_ext]
    except Exception as e:
        STATS[classify(e)] += 1
        links = []
    if not links:
        STATS['no_external_links'] += 1
    for u in links:
        time.sleep(pause)
        try:
            t = fetch(u)
        except Exception as e:
            STATS[classify(e)] += 1
            continue          # one bad page costs that page only
        if len(t) <= 400:
            STATS['fetch_empty_or_short'] += 1
        elif copies_wikipedia(wtext, ext_text=t):
            STATS['page_mirrors_wikipedia'] += 1
        else:
            ext_pages[u] = t
    if not ext_pages:
        return None, 'no usable external reference page'
    claims = []
    for ct in claims_text:
        srcs = [{'org': 'Wikipedia', 'url': wurl, 'quotes': [ct]}]
        for u, t in ext_pages.items():
            qs = ranked_quotes(t, ct, title)
            if qs:
                srcs.append({'org': urllib.parse.urlparse(u).netloc.replace('www.', ''), 'url': u, 'quotes': qs})
        if len(srcs) >= 2:
            claims.append({'id': 'c%d' % (len(claims) + 1), 'text': ct, 'sources': srcs})
    if len(claims) < 2:
        return None, 'fewer than 2 claims with a second source quote'
    top = claims[0]
    return {'id': slug(title), 'topic': title, 'claim': top['text'], 'category': lane, 'wiki_title': title,
            'sources': top['sources'], 'claims': claims, 'origin': 'researcher'}, ''


OFFICIAL_DOMAINS = ('.gov', 'who.int', 'esa.int', 'un.org')


def official_claims(text, title, k=3):
    """Numeric sentences of an official page that are anchored to the subject (subject in the sentence or the one before)."""
    sents = sentences(text)
    out = []
    for i, q in enumerate(sents):
        ctx = (sents[i - 1] + ' ' if i else '') + q
        if re.search(r'\d', q) and '[' not in q and anchored(title, ctx):
            out.append(q)
    return out[:k * 3]


def build_candidate(title, lane, fetch=None, extlinks=None, max_ext=4, pause=0.4):
    """Official-first (GLM/pk 2026-12-08 next step d): claim = a numeric sentence of an OFFICIAL reference page of the
    article (existing single_official rule, Tier B); Wikipedia sentence with the same (number, unit) pairs is added as a
    second source when one exists. Falls back to the Wikipedia-first mode. Gates unchanged."""
    fetch = fetch or df.fetch
    ext = extlinks or (lambda t: df.wiki_extlinks(t, domains=OFFICIAL_DOMAINS, limit=max_ext))
    wurl = df.wiki_url(title)
    try:
        wtext = fetch(wurl)
    except Exception as e:
        STATS[classify(e)] += 1
        return None, 'wiki fetch failed'
    if not title_ok(title, wtext) or len(wtext) < 800:
        STATS['title_not_a_real_entity'] += 1
        return None, 'title filtered (not a plain entity page)'
    try:
        links = ext(title)[:max_ext]
    except Exception as e:
        STATS[classify(e)] += 1
        links = []
    claims = []
    for u in links:
        time.sleep(pause)
        try:
            t = fetch(u)
        except Exception as e:
            STATS[classify(e)] += 1
            continue
        if len(t) <= 400:
            STATS['fetch_empty_or_short'] += 1
            continue
        for q in official_claims(t, title):
            if len(claims) >= 3 or any(c['text'] == q for c in claims):
                continue
            org = urllib.parse.urlparse(u).netloc.replace('www.', '')
            srcs = [{'org': org, 'url': u, 'quotes': [q]}]
            wq = ranked_quotes(wtext, q, title, k=1)
            if wq:
                srcs.append({'org': 'Wikipedia', 'url': wurl, 'quotes': wq})
                STATS['official_claim_two_sources'] += 1
            else:
                STATS['official_claim_single_source'] += 1
            claims.append({'id': 'c%d' % (len(claims) + 1), 'text': q, 'sources': srcs})
    if len(claims) < 2:
        return build_candidate_wiki_first(title, lane, fetch=fetch, extlinks=None if extlinks is None else extlinks, max_ext=3, pause=pause)
    top = claims[0]
    return {'id': slug(title), 'topic': title, 'claim': top['text'], 'category': lane, 'wiki_title': title,
            'sources': top['sources'], 'claims': claims, 'origin': 'researcher-official-first'}, ''
