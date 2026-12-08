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

SENT = re.compile(r'[^.!?\n]+[.!?]')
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
    return [m.group(0).strip() for m in SENT.finditer(text or '') if lo <= len(m.group(0).strip()) <= hi]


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


def claim_sentences(wiki_text, k=3):
    out = []
    for s in sentences(wiki_text[:4000]):
        if re.search(r'\d', s) and '[' not in s and '(' not in s and not re.search(r'\b(19|20)\d\d\b.*\b(19|20)\d\d\b', s):
            out.append(s)
    return out[:k]


def supports(claim, quote, title, min_overlap=3):
    if not anchored(title, quote):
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


def build_candidate(title, lane, fetch=None, extlinks=None, max_ext=3, pause=0.4):
    """Returns (candidate or None, reject_reason). fetch(url)->text, extlinks(title)->[urls] injectable."""
    fetch = fetch or df.fetch
    extlinks = extlinks or (lambda t: df.wiki_extlinks(t, limit=max_ext) or df.wiki_extlinks(t, domains=None, limit=max_ext))   # preferred bot-friendly domains first, then any non-blocklisted https reference
    wurl = df.wiki_url(title)
    try:
        wtext = fetch(wurl)
    except Exception as e:
        STATS[classify(e)] += 1
        return None, 'wiki fetch failed'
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
            qs = [q for q in df._candidate_quotes(t, [ct], k=8)
                  if supports(ct, q, title) and not copies_wikipedia(None, claim=ct, quote=q)][:2]
            if qs:
                srcs.append({'org': urllib.parse.urlparse(u).netloc.replace('www.', ''), 'url': u, 'quotes': qs})
        if len(srcs) >= 2:
            claims.append({'id': 'c%d' % (len(claims) + 1), 'text': ct, 'sources': srcs})
    if len(claims) < 2:
        return None, 'fewer than 2 claims with a second source quote'
    top = claims[0]
    return {'id': slug(title), 'topic': title, 'claim': top['text'], 'category': lane, 'wiki_title': title,
            'sources': top['sources'], 'claims': claims, 'origin': 'researcher'}, ''
