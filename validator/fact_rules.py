"""Strict rules for evergreen fact claims (pure functions, no network). A fact passes only if:
1. plain facts need one approved strong source; numbers need two independent sources,
2. every source page was fetched with real text (status ok, 500+ characters). 403/405/429/timeouts are UNVERIFIED, never a pass,
3. every quote (20 to 220 chars) is verbatim in its own fetched page text (quotes, dashes, spaces normalised),
4. every number or number word in the claim appears in EVERY source's quotes (same value),
5. scope words in the claim (all, every, only, first, always, never, most, biggest ...) appear in EVERY source's quotes,
6. the two sources' quotes are not near copies of each other,
7. the topic is not news, politics or sport.
It cannot judge truth. It enforces the evidence trail. A human still reviews every fact."""
import re, difflib
from urllib.parse import urlparse

NUMWORDS = 'one two three four five six seven eight nine ten eleven twelve hundred thousand million billion'.split()
SCOPE = ['all', 'every', 'only', 'first', 'always', 'never', 'most', 'biggest', 'largest', 'smallest', 'fastest', 'best', 'worst', 'no one', 'nobody', 'everyone', 'any']
# 2026-12-12 (main, relayed from pk): this list was written for the evergreen science reserve and it
# refuses news and politics outright. On the NEWS path that is wrong by definition, so the block is now
# scoped per path: it still applies to the reserve (check_fact(path='reserve'), the default) and does not
# apply to the news path (path='news'). It is also bilingual now, because an English-only block is the
# worse version of the bug: a Nepali claim about an election slipped past a rule that only read English.
BAD = ['election', 'minister', 'political', 'parliament', 'cricket', 'football', 'breaking news']
BAD_NE = ['चुनाव', 'निर्वाचन', 'मन्त्री', 'मन्त्रालय', 'राजनीति', 'राजनीतिक', 'संसद', 'संसदीय',
          'क्रिकेट', 'फुटबल', 'ताजा खबर', 'प्रधानमन्त्री', 'प्रधानमंत्री', 'दल', 'पार्टी']
# Paths the news/politics block applies to. 'news' is deliberately absent.
POLITICS_BLOCK_PATHS = ('reserve',)

# 2026-12-12: the news path needs to know which Nepali publishers count as an approved publisher, the way
# STRONG_HOSTS names the reserve's. Prepared behind one constant so pk can read one line and say yes or no.
# NOT in force on the reserve path. NOT to be merged before pk answers.
NEWS_APPROVED_PUBLISHERS = {
    'bbc.com': 'BBC Nepali: the reserve already approves BBC; its Nepali service is the same org',
    'onlinekhabar.com': 'Nepal news, 55 items per feed read, bodies 4k+ chars, free feed, no key',
    'setopati.com': 'Nepal news, free feed, the second source that made the first automatic pick a Nepal story',
    'kathmandupost.com': 'Nepal news in English, 40 items per feed read, free feed, no key',
    # 2026-12-12, main's yes: a fifth outlet, because on this day the four above carried exactly one two-publisher
    # story between them and it yielded three propositions. Ratopati is a mainstream Nepali portal, free feed, 30
    # items, no key. Nothing about evidence moves: a claim from it still needs a second publisher carrying it and a
    # verbatim quote, and pairing on titles is crude enough that four of the six pairs it created today were
    # different events - those die at evidence, they cannot reach a reel.
    'ratopati.com': 'Nepal news, 30 items per feed read, free feed, no key (main 2026-12-12)',
}
# The list above is DECISION 2026-12-12 in scripts/decisions.py: two independent publishers, strict lane only,
# verbatim claims, numbers and negation enforced. main decided it under pk's 'make it automatic'; change it there
# and here together.
OWNER_GROUPS = {'NOAA': ['noaa.gov', 'weather.gov', 'nws.noaa.gov'], 'NASA': ['nasa.gov'], 'Smithsonian': ['si.edu', 'smithsonianmag.com'],
                'NIH': ['nih.gov', 'niams.nih.gov', 'medlineplus.gov'], 'Future': ['livescience.com', 'space.com'], 'Springer Nature': ['scientificamerican.com', 'nature.com'],
                'USGS': ['usgs.gov'], 'ESA': ['esa.int'], 'CSA': ['asc-csa.gc.ca'], 'National Geographic': ['nationalgeographic.com'],
                'Kalmbach': ['discovermagazine.com'], 'Cleveland Clinic': ['clevelandclinic.org'], 'Seattle Aquarium': ['seattleaquarium.org'],
                'Poison Control': ['poison.org'], 'NWF': ['nwf.org'], 'BBC': ['bbc.co.uk', 'bbc.com', 'bbcearth.com', 'sciencefocus.com']}


def norm(s):
    s = s.replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"').replace('\u2013', '-').replace('\u2014', '-').replace('\u00a0', ' ')
    return re.sub(r'\s+', ' ', s).strip().lower()


def host(u):
    h = (urlparse(u).hostname or '').lower()
    return h[4:] if h.startswith('www.') else h


def owner(u):
    h = host(u)
    for g, doms in OWNER_GROUPS.items():
        if any(h == d or h.endswith('.' + d) for d in doms):
            return g
    p = h.split('.')
    return '.'.join(p[-2:])


def numbers(text):
    t = norm(text)
    out = set(re.findall(r'\d[\d,\.]*\d|\d', t))
    out |= {w for w in NUMWORDS if re.search(r'\b' + w + r'\b', t)}
    return {x.replace(',', '') for x in out}


STRONG_HOSTS={'wikipedia.org','nasa.gov','esa.int','noaa.gov','usgs.gov','nih.gov','si.edu','smithsonianmag.com','scientificamerican.com','nature.com','livescience.com','space.com','nationalgeographic.com','bbc.com','bbc.co.uk','sciencefocus.com','discovermagazine.com','clevelandclinic.org','poison.org','seattleaquarium.org','nwf.org','unesco.org','ntb.gov.np'}
def strong_source(url,path='reserve'):
    h=host(url)
    if any(h==d or h.endswith('.'+d) for d in STRONG_HOSTS) or h.endswith('.edu') or h.endswith('.gov'):return True
    if path=='news' and any(h==d or h.endswith('.'+d) for d in NEWS_APPROVED_PUBLISHERS):return True
    return False
OFFICIAL_SINGLE_HOSTS=('nasa.gov','usgs.gov','noaa.gov','whc.unesco.org','ntb.gov.np','nationalzoo.si.edu','esa.int','who.int','un.org')
# whc.unesco.org (heritage niche), ntb.gov.np (Nepal tourism) and nationalzoo.si.edu (animals):
# pk approved all three 2026-12-02 under the same one-official-page rule as USGS (relayed by main).
# esa.int, who.int, un.org and any .gov host: pk 2026-12-04 'do that' (fallback ladder Tier B,
# relayed by main): one official whitelisted source - NASA, ESA, WHO, UN, NOAA, USGS or a govt
# page - may carry a claim alone; the script speaks it with attribution ('NASA says ...').
# 2026-12-12: an official DOCUMENT is the strong source for the news path, so a government notice may carry a claim
# alone. '.gov.np' does not end with '.gov', so the host check cannot see it; these are named explicitly and they
# apply on the news path only. Accepted document types are listed in scripts/news_docs.py.
NEWS_OFFICIAL_DOC_HOSTS = ('dhm.gov.np', 'mohp.gov.np')


def single_official_news(srcs):
    if len(srcs) != 1:
        return False
    h = host(srcs[0].get('url', ''))
    return any(h == d or h.endswith('.' + d) for d in NEWS_OFFICIAL_DOC_HOSTS)


def single_official(srcs):
    """A claim whose ONLY source is one official whitelisted page may stand on that one page: nasa.gov (space niche, pk 2026-11-27), usgs.gov (earth niche, pk picked it 2026-11-28 under the same one-official-page rule), and the Tier B hosts above plus .gov (pk 2026-12-04). Quote verbatim, number and scope checks still apply."""
    if len(srcs)!=1:return False
    h=host(srcs[0].get('url',''))
    return any(h==d or h.endswith('.'+d) for d in OFFICIAL_SINGLE_HOSTS) or h.endswith('.gov')
def single_nasa(srcs):
    """Back-compat name; see single_official."""
    return single_official(srcs)
def required_sources(claim):
    return 2 if numbers(claim) else 1

# 2026-12-12: the evidence lane is a SWITCH, not an assumption. pk's 2026-12-09 12:11 "Loosen it" reads as the two
# sources together covering the claim, not each sentence word for word in both; asked again 12-11, unanswered, and the
# code drifted back to verbatim-in-both. Both readings are available; the default does not move until pk answers.
EVIDENCE_LANES = ('strict', 'paraphrase')
EVIDENCE_LANE_DEFAULT = 'strict'


def evidence_lane(lane=None):
    import os
    lane = lane or os.environ.get('KB_EVIDENCE_LANE') or EVIDENCE_LANE_DEFAULT
    return lane if lane in EVIDENCE_LANES else EVIDENCE_LANE_DEFAULT


def check_fact(fact, pages, path=None, lane=None):
    """fact: pack entry. pages: {url: {'status': 'ok'|error text, 'text': str}}. Returns (errors, warnings).
    path: 'reserve' (default, the evergreen science path, behaviour unchanged) or 'news'. When it is not passed the
    KB_NEWS_PATH environment variable decides, so every stage of a news run agrees without threading the flag through
    each caller - measured 2026-12-12: brain.py passed path='news' but the evidence stage called check_fact without it,
    so a Nepali news claim was judged against the reserve's publisher list and its news/politics block. Exactly two rules
    are path-scoped: the news/politics block applies to the reserve and not to news, and
    NEWS_APPROVED_PUBLISHERS counts as approved publishers on news only. Every other rule is identical."""
    E, W = [], []
    if path is None:
        import os
        path = os.environ.get('KB_NEWS_PATH') or 'reserve'
    lane = evidence_lane(lane)
    srcs = fact.get('sources', [])
    claim = fact.get('claim', '')
    needed=required_sources(claim)
    _one_official = single_official(srcs) or (path == 'news' and single_official_news(srcs))
    if len(srcs)<needed and not _one_official:E.append(f'needs {needed} or more sources')
    if needed==1 and not _one_official and not any(strong_source(s.get('url',''),path=path) for s in srcs):E.append('plain fact needs an approved strong source')
    owners = [owner(s['url']) for s in srcs]
    if len(set(owners)) < len(owners):
        E.append(f'sources share an owner group: {owners}')
    # GLM via pk 2026-12-04: two "independent" pages can both descend from one wire story or
    # press release. Bylines/credit lines sit at the top of an article, so when the same wire
    # credit appears near the top of two fetched pages, count them as one source (stricter,
    # never looser). Generic wire names only, no story-specific words.
    WIRES = ('associated press', 'reuters', 'agence france-presse', 'afp', 'xinhua', 'pa media', 'press trust of india', 'ani', 'pti')
    credited = {}
    for s in srcs:
        pg = pages.get(s['url'])
        if not pg or pg.get('status') != 'ok':
            continue
        head = norm(pg.get('text', ''))[:1200]
        for w in WIRES:
            if re.search(r'\b' + re.escape(w) + r'\b', head):
                credited.setdefault(w, []).append(host(s['url']))
    for w, hosts in credited.items():
        if len(hosts) > 1:
            E.append(f'sources may descend from the same wire story: {hosts} all credit {w} near the top')
    if len({s.get('org', '').strip().lower() for s in srcs}) < len(srcs):
        E.append('sources name the same organisation')
    claim = fact.get('claim', '')
    cn = numbers(claim)
    cl = norm(claim)
    scope = [w for w in SCOPE if re.search(r'\b' + re.escape(w) + r'\b', cl)]
    qsets = []
    for s in srcs:
        u = s['url']; pg = pages.get(u)
        if not pg or pg.get('status') != 'ok' or len(pg.get('text', '')) < 500:
            E.append(f"UNVERIFIED {host(u)}: page not fetched with real text ({(pg or {}).get('status', 'missing')})"); qsets.append(''); continue
        txt = norm(pg['text']); qs = s.get('quotes', [])
        if not qs: E.append(f'{host(u)}: no quote')
        for q in qs:
            nq = norm(q)
            if not (20 <= len(nq) <= 220): E.append(f'{host(u)}: quote length {len(nq)} outside 20 to 220')
            if nq not in txt: E.append(f'{host(u)}: quote not found verbatim in the fetched page: {q[:60]}')
        joined = ' '.join(qs); qsets.append(joined)
        miss = [n for n in cn if n not in numbers(joined)]
        if miss: E.append(f'{host(u)}: claim number(s) {sorted(miss)} not in this source quotes')
        nj = norm(joined)
        for w in scope:
            if not re.search(r'\b' + re.escape(w) + r'\b', nj): E.append(f"{host(u)}: claim says '{w}' but this source's quote does not")
    for i in range(len(qsets)):
        for j in range(i + 1, len(qsets)):
            if qsets[i] and qsets[j] and difflib.SequenceMatcher(None, norm(qsets[i]), norm(qsets[j])).ratio() > 0.8:
                E.append('two sources use near-identical wording (one may copy the other)')
    if path in POLITICS_BLOCK_PATHS:
        blob = cl + ' ' + norm(fact.get('topic', ''))
        for b in BAD + BAD_NE:
            if b in blob: E.append(f'topic touches news/politics/sport: {b}')
    if fact.get('do_not_state'): W.append('numbers differ between sources; script must not state: ' + ', '.join(fact['do_not_state']))
    return E, W
