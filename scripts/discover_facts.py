#!/usr/bin/env python3
"""Automatic topic discovery (pk 2026-12-01: 'it should pick automatically any topic').

When the approved fact pool runs out, the writer provider PROPOSES new evergreen
science/nature fact candidates. Nothing is admitted on the model's word. Two stages:

1. PROPOSE: the model suggests topics, claims and real source URLs (no quotes - a
   model cannot copy text it cannot see, so asking it for quotes only invites
   paraphrases that fail admission).
2. EXTRACT: each source page is fetched live, the page text is handed back to the
   model, and it copies VERBATIM quotes out of the actual fetched text.

Every candidate then passes the SAME gates as a hand-written pack fact: the offline
pack audit (fact_pack_audit.audit_fact) plus the live evidence rules
(validator/fact_rules.check_fact on the freshly fetched pages). Any error rejects the
candidate; rejection reasons are recorded. Accepted facts are written to
new-story/discovery.json, and with --apply appended to assets/facts/fact_pack.json
(marked discovered=true, note records the live verification date).

Bounds: one proposal call plus at most one extraction call per candidate per run,
at most --max candidates, model temperature fixed. No gate is loosened. Free tiers
only; keys come from env, never printed.
Usage: discover_facts.py --out new-story [--apply] [--max 6]
"""
import json, os, re, sys, datetime, urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts')); sys.path.insert(0, str(ROOT / 'validator'))
import sourcepack
import fact_rules
from fact_pack_audit import audit_fact

PACK = ROOT / 'assets/facts/fact_pack.json'
BAD_WORDS = re.compile(r'\b(election|minister|political|parliament|cricket|football|breaking news|celebrity|death|killed|war|shoot)\b', re.I)
PROPOSE_PROMPT = """You are the research desk of a science-facts reel channel. Propose EXACTLY {n} NEW evergreen science, animal, earth, space, body, plant or technology facts that make people say "I did not know that". Rules:
- Do NOT repeat or rephrase these covered topics: {covered}.
- No politics, news, celebrities, sports, deaths, war, religion or health advice. Evergreen science only.
- Technology facts (category tech) cover computing and AI: how something works, or a surprising true story from its history, well documented on Wikipedia. Never product launches, company news, release dates, prices or people.
- Sources: for every fact give (a) the exact Wikipedia article title about it (field wiki_title) and (b) 1-2 OTHER strong source pages as real URLs you are confident exist TODAY Give 3-4 DIFFERENT external URLs from livescience.com, smithsonianmag.com, scientificamerican.com, nationalgeographic.com, bbc.com, nature.com, science.org, nasa.gov, noaa.gov. Do NOT use britannica.com (bot-blocked). A URL that does not really exist gets the whole fact rejected, so only give URLs you are sure exist - prefer articles you know well over plausible-looking paths. Pick pages whose text directly states the fact.
- The claim is one plain sentence, no numbers unless every source states the same number.
- claims: REQUIRED, at least 3 short sub-claims the reel can speak (ids c1, c2, c3, ...), each naming the URLs of 2 independent sources from your source list that support it. A candidate with fewer than 3 sub-claims is a failed proposal.
- do_not_state: things the sources do NOT support that a script might be tempted to say.
- Do NOT write quotes. Quote extraction happens later from the fetched pages.
Reply ONLY JSON: {{"candidates":[{{"id":"short-slug","topic":"5-9 word hook topic","claim":"one sentence","category":"animal|earth|space|body|plant|ocean|science|tech","wiki_title":"Exact Wikipedia article title","sources":[{{"org":"...","url":"..."}}],"claims":[{{"id":"c1","text":"...","sources":[{{"org":"...","url":"..."}}]}}],"do_not_state":["..."]}}]}}"""

EXTRACT_PROMPT = """Below are excerpts fetched live from web pages about this fact:
TOPIC: {topic}
CLAIM: {claim}
SUB-CLAIMS:
{claims_block}

PAGE EXCERPTS:
{pages_block}

Under each URL, VERBATIM CANDIDATE QUOTES lists real sentences copied character-for-character from that page (some may come from beyond the excerpt window). PREFER copying from that list when a sentence supports a claim - copying one guarantees the quote is verbatim. SHARED-SPAN SENTENCES lists sentences whose wording also appears word-for-word in another source's page: when one of them supports a claim, copy it for BOTH sources, because the evidence stage needs wording two sources share. You may still quote any other sentence visible in the excerpt.

Your main job is the SUB-CLAIMS: for EVERY sub-claim, copy 1-2 VERBATIM quotes (20-220 characters each) from the excerpts of the URLs listed for it. Then do the same for the top CLAIM. A quote must be an exact character-for-character substring of that page - copy, never paraphrase, and never restate the claim in your own words (a paraphrase is ALWAYS rejected, which kills the whole fact). Search each excerpt thoroughly before giving up on a claim. If a listed URL's excerpt truly contains no usable quote for a claim, drop that URL from that claim; only mark a claim "drop": true when it ends up with fewer than 2 URLs with quotes.
Reply ONLY JSON: {{"sources":[{{"url":"...","quotes":["..."]}}],"claims":[{{"id":"c1","drop":false,"sources":[{{"url":"...","quotes":["..."]}}]}}]}}"""

MAX_PAGES_PER_CAND = 6
EXCERPT_CHARS = 3500
# external domains accepted from Wikipedia reference links (bot-friendly, strong sources)
EXT_DOMAINS = ('livescience.com', 'smithsonianmag.com', 'scientificamerican.com', 'nationalgeographic.com',
               'bbc.com', 'bbc.co.uk', 'nature.com', 'science.org', 'nasa.gov', 'noaa.gov', 'usgs.gov',
               'sciencedaily.com', 'phys.org', 'earthsky.org')
# never used even as a fallback: bot-blocked, paywalled, non-article, or demonstrably
# unquotable here (web.archive.org snapshots fail the supporting-quote audit every run)
EXT_BLOCKLIST = ('wikipedia.org', 'wikimedia.org', 'wikidata.org', 'britannica.com', 'doi.org', 'jstor.org',
                 'sciencedirect.com', 'link.springer.com', 'onlinelibrary.wiley.com', 'tandfonline.com',
                 'researchgate.net', 'web.archive.org', 'youtube.com', 'facebook.com', 'instagram.com',
                 'twitter.com', 'x.com')
_RESOLVED = {}


GENERIC = {'than', 'then', 'that', 'this', 'with', 'from', 'longer', 'shorter', 'bigger', 'smaller',
           'faster', 'slower', 'more', 'most', 'less', 'least', 'about', 'over', 'under', 'world',
           'time', 'year', 'years', 'many', 'much', 'really', 'actually', 'people', 'every', 'only',
           'even', 'just', 'like', 'into', 'when', 'what', 'some', 'very', 'make', 'makes', 'made',
           'take', 'takes', 'keep', 'keeps'}


def norm_words(text):
    return set(re.findall(r'[a-z]{4,}', (text or '').lower()))


def topic_words(text):
    return norm_words(text) - GENERIC


def wiki_url(title):
    return 'https://en.wikipedia.org/w/api.php?action=query&prop=extracts&explaintext=1&format=json&redirects=1&titles=' + urllib.parse.quote(title)


def _wiki_extract(title):
    d = json.loads(sourcepack.get(wiki_url(title)))
    text = re.sub(r'\s+', ' ', ' '.join(p.get('extract', '') for p in d.get('query', {}).get('pages', {}).values()))
    pages = d.get('query', {}).get('pages', {})
    for pg in pages.values():
        if pg.get('extract'):
            _RESOLVED[title] = pg.get('title', title)
    return text


def wiki_extlinks(title, domains=EXT_DOMAINS, limit=4):
    """Real external reference URLs of the resolved Wikipedia article. Unlike model-invented
    URLs, these exist by construction. `domains` restricts to the preferred bot-friendly
    list; domains=None accepts any https reference minus EXT_BLOCKLIST (fallback only)."""
    title = _RESOLVED.get(title, title)
    url = ('https://en.wikipedia.org/w/api.php?action=query&prop=extlinks&ellimit=200&format=json&titles='
           + urllib.parse.quote(title))
    try:
        d = json.loads(sourcepack.get(url))
    except Exception:
        return []
    out = []
    for pg in d.get('query', {}).get('pages', {}).values():
        for l in pg.get('extlinks', []):
            u = l.get('*', '')
            if not u.startswith('https://') or any(b in u for b in EXT_BLOCKLIST):
                continue
            if domains is None or any(dom in u for dom in domains):
                out.append(u)
    return list(dict.fromkeys(out))[:limit]


def _append_ok_sources(cand, pages):
    """Fold every live fetched non-wiki page into the candidate's source lists (idempotent)."""
    ok_refs = [u for u in pages if 'wikipedia.org' not in u and pages[u]['status'] == 'ok' and len(pages[u]['text']) > 400]
    for u in ok_refs:
        if all(s2.get('url') != u for s2 in cand.get('sources', [])):
            cand.setdefault('sources', []).append({'org': urllib.parse.urlparse(u).netloc.replace('www.', ''), 'url': u})
    for c in cand.get('claims', []):
        have = {s.get('url') for s in c.get('sources', [])}
        for u in ok_refs:
            if u not in have:
                c.setdefault('sources', []).append({'org': urllib.parse.urlparse(u).netloc.replace('www.', ''), 'url': u})


def enrich_from_wiki(cand, pages, wt, domains=EXT_DOMAINS, limit=4):
    """Fetch real reference links from the candidate's Wikipedia article and fold the live
    ones into the candidate's source lists. A model-invented URL that 404s is replaced by a
    page that exists by construction; every later gate (offline audit, live evidence,
    writable) judges the substituted pages exactly as before."""
    for u in wiki_extlinks(wt, domains=domains, limit=limit):
        if u not in pages:
            try:
                pages[u] = {'status': 'ok', 'text': fetch(u)}
            except Exception as exc:
                pages[u] = {'status': type(exc).__name__ + ': ' + str(exc)[:80], 'text': ''}
    _append_ok_sources(cand, pages)


def fetch(url):
    if 'wikipedia.org/w/api.php' in url:
        title = urllib.parse.unquote(urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get('titles', [''])[0])
        text = _wiki_extract(title)
        if len(text) < 400:
            # title guess missed: resolve the real article title via OpenSearch, once.
            # Accept the suggestion only if it shares a content word with the requested
            # title - an unrelated article is worse than no article.
            s = json.loads(sourcepack.get('https://en.wikipedia.org/w/api.php?action=opensearch&limit=1&format=json&search=' + urllib.parse.quote(title)))
            if len(s) > 1 and s[1] and norm_words(title) & norm_words(s[1][0]):
                text = _wiki_extract(s[1][0])
        return text
    p = sourcepack.T()
    p.feed(sourcepack.get(url))
    return re.sub(r'\s+', ' ', ' '.join(sourcepack.norm(x) for x in ''.join(p.o).split('\n') if len(sourcepack.norm(x)) > 25))


def shape_problems(cand, existing_ids, existing_topics):
    """Deterministic rejects before any network or model trust: shape, dupes, banned scope."""
    P = []
    fid = cand.get('id', '')
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{2,30}', fid or ''):
        P.append('id is not a clean slug')
    if fid in existing_ids:
        P.append('id already in the pack')
    words = topic_words(cand.get('topic') + ' ' + cand.get('claim'))
    for t in existing_topics:
        shared = words & topic_words(t)
        if len(shared) >= 2:
            P.append('too close to covered topic %r (shares %s)' % (t, sorted(shared)[:3]))
            break
    blob = json.dumps(cand, ensure_ascii=False)
    if BAD_WORDS.search(blob):
        P.append('banned scope word in fact: ' + BAD_WORDS.search(blob).group(0))
    if not cand.get('topic') or not cand.get('claim'):
        P.append('missing topic or claim')
    has_wiki = bool((cand.get('wiki_title') or '').strip())
    if not cand.get('claims'):
        P.append('no sub-claims')  # same minimum as the pack audit
    urls = [s.get('url', '') for s in cand.get('sources', [])]
    if len(urls) + (1 if has_wiki else 0) < 2:
        P.append('fewer than 2 source URLs on the top claim')
    for c in cand.get('claims', []):
        if not c.get('text'):
            P.append('claim %s: missing text' % c.get('id'))
        if len([s.get('url', '') for s in c.get('sources', [])]) + (1 if has_wiki else 0) < 2:
            P.append('claim %s: fewer than 2 source URLs' % c.get('id'))
    return P


def offline_problems(cand, existing_ids, existing_topics):
    """Full offline gate (post-extraction): shape + the pack audit hand-written facts pass."""
    return shape_problems(cand, existing_ids, existing_topics) + audit_fact(cand)


def fetch_pages(cand):
    urls = list(dict.fromkeys(s['url'] for s in cand.get('sources', []) + [s for c in cand.get('claims', []) for s in c.get('sources', [])]))
    pages = {}
    for u in urls:
        try:
            pages[u] = {'status': 'ok', 'text': fetch(u)}
        except Exception as exc:
            pages[u] = {'status': type(exc).__name__ + ': ' + str(exc)[:80], 'text': ''}
    return pages


def _candidate_quotes(text, claim_texts, k=8):
    """Real 20-220 char sentences sliced from the page, ranked by content-word overlap with
    the claim texts. Every candidate is verbatim by construction, so a model that copies
    from this list cannot paraphrase (observed 2026-12-04: extraction replies restated the
    claim as the 'quote', e.g. wood-frog run 47246931325, and the fact died at the audit)."""
    want = set()
    for ct in claim_texts:
        want |= (topic_words(ct) - GENERIC)
    scored = []
    for m in re.finditer(r'[^.!?\n]+[.!?]', text or ''):
        s = m.group(0).strip()
        if not (20 <= len(s) <= 220):
            continue
        overlap = len((topic_words(s) - GENERIC) & want)
        if overlap:
            scored.append((overlap, s))
    scored.sort(key=lambda x: -x[0])
    out, seen = [], set()
    for _, s in scored:
        if s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
        if len(out) >= k:
            break
    return out


def _shared_span_sentences(shown, min_tokens=8, k=4):
    """Sentences of each shown page that share an 8+ token verbatim run with another
    shown page. The write stage admits a discovered fact only when 2+ sources carry the
    same wording (brain.py M01), so extraction should know which sentences can anchor
    that. Deterministic, no model: every listed sentence is a real substring of its page.
    """
    from verbatim_support import _pair_spans, tokens
    out = {u: [] for u, _, _ in shown}
    toks = [(u, t, tokens(t)) for u, t, _ in shown]
    for x in range(len(shown)):
        for y in range(x + 1, len(shown)):
            for sp in sorted(_pair_spans(toks[x][2], toks[y][2], min_tokens), key=len, reverse=True):
                win = sp[:min_tokens]
                for u, t, tk in (toks[x], toks[y]):
                    if len(out[u]) >= k:
                        continue
                    for m in re.finditer(r'[^.!?\n]+[.!?]', t or ''):
                        s = m.group(0).strip()
                        if not (20 <= len(s) <= 220):
                            continue
                        st = tokens(s)
                        if any(st[i:i + min_tokens] == win for i in range(len(st) - min_tokens + 1)):
                            if s not in out[u]:
                                out[u].append(s)
                            break
    return out


def _flex_regex(q):
    out = []
    for ch in q:
        if ch in "'‘’`":
            out.append("['‘’`]")
        elif ch in '"“”':
            out.append('["“”]')
        elif ch in '-–—':
            out.append('[-–—]')
        elif ch.isspace():
            out.append(r'\s+')
        else:
            out.append(re.escape(ch))
    return re.compile(''.join(out))


def repair_quote(q, text):
    """If the model's quote differs from the page only in typography (curly vs straight
    quotes, dash variants, whitespace), replace it with the page's exact substring.
    The stored quote stays truly verbatim; anything worse is left for the gate to reject."""
    if q in text:
        return q
    m = _flex_regex(q).search(text)
    return m.group(0) if m else q


def extract_quotes(cand, pages):
    """Stage 2: the model copies verbatim quotes out of the fetched page text. Returns problems."""
    import llm
    orig_claims = json.loads(json.dumps(cand.get('claims', [])))
    ok_pages = [(u, p['text']) for u, p in pages.items() if p['status'] == 'ok' and len(p['text']) > 400]
    ok_urls = {u for u, _ in ok_pages}
    if len(ok_urls) < 2:
        return ['fewer than 2 source pages fetched successfully: ' + '; '.join('%s=%s' % (u, p['status']) for u, p in pages.items())][:1] + \
               ['%s -> %s' % (u, p['status']) for u, p in pages.items() if p['status'] != 'ok'][:4]
    claims_block = '\n'.join('- %s (id %s), sources: %s' % (c.get('text', ''), c.get('id', '?'), ', '.join(s['url'] for s in c.get('sources', [])))
                             for c in cand.get('claims', []))
    claim_texts = [cand.get('claim', '')] + [c.get('text', '') for c in cand.get('claims', [])]
    # Rank pages by claim-relevant sentence count so the MAX_PAGES_PER_CAND slots go to the
    # pages most likely to hold the claim, not to whatever order the URLs were appended in
    # (2026-12-04 replay: enriched reference pages landed past slot 6, never reached the
    # prompt, got no quote, and the audit rejected the candidate for a quoteless source).
    hinted = [(u, t, _candidate_quotes(t, claim_texts)) for u, t in ok_pages]
    hinted.sort(key=lambda x: -len(x[2]))
    shown = hinted[:MAX_PAGES_PER_CAND]
    shared = _shared_span_sentences(shown)
    def _page_block(u, t, hints):
        hint_text = ('VERBATIM CANDIDATE QUOTES FROM THIS PAGE:\n' +
                     '\n'.join('%d. "%s"' % (i + 1, h) for i, h in enumerate(hints))) if hints else 'VERBATIM CANDIDATE QUOTES FROM THIS PAGE: (none found by overlap; quote any sentence from the excerpt)'
        ss = shared.get(u) or []
        shared_text = ('SHARED-SPAN SENTENCES (this wording also appears word-for-word in another source):\n' +
                       '\n'.join('%d. "%s"' % (i + 1, s) for i, s in enumerate(ss))) if ss else 'SHARED-SPAN SENTENCES: (none shared with another shown page)'
        return 'URL: %s\n"""%s"""\n%s\n%s' % (u, t[:EXCERPT_CHARS], hint_text, shared_text)
    pages_block = '\n\n'.join(_page_block(u, t, h) for u, t, h in shown)
    prompt = EXTRACT_PROMPT.format(topic=cand['topic'], claim=cand['claim'], claims_block=claims_block or '(none)', pages_block=pages_block)
    reply, meta = llm.run('research', prompt, temperature=0.3,
                          shape='{"sources":[{"url":"","quotes":[""]}],"claims":[{"id":"","drop":false,"sources":[{"url":"","quotes":[""]}]}]}')
    if not reply:
        return ['quote extraction returned nothing']
    by_url = {s.get('url'): [q for q in s.get('quotes', []) if isinstance(q, str) and 20 <= len(q) <= 220]
              for s in reply.get('sources', [])}
    # Keep only sources that carry at least one verbatim quote. A listed source without a
    # quote is unverified support and the pack audit rejects the whole fact for it; pruning
    # it changes no gate - every claim still needs 2+ distinct quote-carrying sources.
    cand['sources'] = [{'org': s.get('org', ''), 'url': s['url'], 'quotes': by_url[s['url']]}
                       for s in cand.get('sources', []) if s.get('url') in ok_urls and by_url.get(s['url'])]
    claims_out = []
    ex_claims = {c.get('id'): c for c in reply.get('claims', [])}
    for c in cand.get('claims', []):
        ex = ex_claims.get(c.get('id')) or {}
        if ex.get('drop'):
            continue
        ex_by_url = {s.get('url'): [q for q in s.get('quotes', []) if isinstance(q, str) and 20 <= len(q) <= 220]
                     for s in ex.get('sources', [])}
        # fallback: reuse URL-level quotes the model returned for the top claim when
        # it omitted this claim - the verbatim/scope/number gates still decide support
        for u, qs in by_url.items():
            ex_by_url.setdefault(u, qs)
        srcs = [{'org': s.get('org', ''), 'url': s['url'], 'quotes': ex_by_url[s['url']]}
                for s in c.get('sources', []) if s.get('url') in ok_urls and ex_by_url.get(s['url'])]
        claims_out.append({'id': c.get('id'), 'text': c['text'], 'sources': srcs})
    cand['claims'] = claims_out
    for group in [cand.get('sources', [])] + [c.get('sources', []) for c in cand.get('claims', [])]:
        for s in group:
            text = (pages.get(s.get('url')) or {}).get('text', '')
            s['quotes'] = [repair_quote(q, text) for q in s.get('quotes', [])]
    if not any(s['quotes'] for s in cand['sources']):
        return ['extraction found no verbatim quote for the top claim']
    if not claims_out:
        diag = 'ok_pages=%d top_quoted=%d ex_claim_ids=%s claim_src_urls=%s' % (
            len(ok_urls), sum(1 for s in cand['sources'] if s['quotes']), sorted(ex_claims),
            {c.get('id'): [s.get('url', '')[:60] for s in c.get('sources', [])] for c in orig_claims})
        return ['no sub-claims survived extraction (no verbatim quotes found)', diag]
    return []


def live_problems(cand, pages):
    """The same live evidence gates verify_facts.py applies to hand-written facts."""
    E = []
    e, w = fact_rules.check_fact(cand, pages)
    E += e
    for c in cand.get('claims', []):
        e2, w2 = fact_rules.check_fact({'topic': cand['topic'], 'claim': c['text'], 'sources': c['sources']}, pages)
        E += ['claim %s: %s' % (c.get('id'), x) for x in e2]
    return E


def writable_problems(cand, pages):
    """The exact condition the write stage's pre-model skip uses (brain.py): when the
    fetched sources share no verbatim cross-source span and claim-from-quote cannot
    build 2+ claims, the story build skips the topic AFTER admission and the run ends
    with no video (2026-12-04 run 47226906976: glass-sponge-fiber-optics admitted by
    every discovery gate, then M01-skipped, 0 other candidates tried). Rejecting the
    candidate HERE lets discovery try the next one in the same run. Deterministic,
    no model calls, gates unchanged - admission now requires what the write stage needs."""
    from verbatim_support import common_spans, filter_by_quotes
    from fetched_quote_bank import quote_bank
    from claim_from_quote import build_ledger
    # Judge only the fact's listed sources: the write stage (brain.py) fetches exactly
    # F['sources'], so a span that lives on an enriched page that extraction pruned away
    # does NOT make the topic writable (run 47254888848: 3 admitted topics M01-skipped
    # for exactly this mismatch). Same rule, same inputs as the write stage - tightened
    # to predict it faithfully, not loosened.
    keep = {s.get('url') for s in cand.get('sources', [])}
    plist = [{'url': u, 'publisher': urllib.parse.urlparse(u).netloc.replace('www.', ''), 'text': pg['text']}
             for u, pg in pages.items() if u in keep and pg.get('status') == 'ok' and len(pg.get('text', '')) > 400]
    if len(plist) < 2:
        return ['fewer than 2 fetched source pages carry text, so no 2-source verbatim span is possible']
    bank = quote_bank(plist)
    if filter_by_quotes(common_spans(plist), [v['quote'] for v in bank.values()]):
        return []
    det = build_ledger(cand, plist, extra_quotes=bank.values())
    if det and len(det['claims']) >= 2:
        return []
    return ['fetched sources share no verbatim cross-source span, so no claim can pass the 2-source '
            'verbatim gate here (the write stage would skip this topic before model calls)']


def discover(outdir, maxn=6, apply=False):
    import llm
    outdir = Path(outdir); outdir.mkdir(exist_ok=True)
    pack = json.loads(PACK.read_text())
    existing_ids = {f['id'] for f in pack['facts']}
    existing_topics = [f['topic'] for f in pack['facts']]
    hist = json.loads((ROOT / 'assets/facts/used_history.json').read_text())
    covered = existing_topics + [t.replace('-', ' ') for t in hist.get('gate_blocked_topics', [])]
    prompt = PROPOSE_PROMPT.format(n=maxn, covered='; '.join(covered))
    reply, meta = llm.run('research', prompt, temperature=0.7,
                          shape='{"candidates":[{"id":"","topic":"","claim":"","category":"","sources":[{"org":"","url":""}],"claims":[{"id":"c1","text":"","sources":[{"org":"","url":""}]}],"do_not_state":[""]}]}')
    cands = (reply or {}).get('candidates') or []
    if not cands:
        raise SystemExit('discovery: provider returned no candidates')
    accepted, rejected = [], []
    for cand in cands[:maxn]:
        P = shape_problems(cand, existing_ids, existing_topics)
        if P:
            rejected.append({'id': cand.get('id'), 'stage': 'shape', 'reasons': P})
            continue
        wt = (cand.get('wiki_title') or '').strip()
        if wt:
            wsrc = {'org': 'Wikipedia', 'url': wiki_url(wt)}
            cand['sources'] = [wsrc] + cand.get('sources', [])
            for c in cand.get('claims', []):
                c['sources'] = [dict(wsrc)] + c.get('sources', [])
        # normalize any article-style Wikipedia URLs the model invented into the API form
        for group in [cand.get('sources', [])] + [c.get('sources', []) for c in cand.get('claims', [])]:
            for s in group:
                m = re.match(r'https?://en\.wikipedia\.org/wiki/([^#?]+)', s.get('url', ''))
                if m:
                    s['url'] = wiki_url(urllib.parse.unquote(m.group(1)).replace('_', ' '))
        pages = fetch_pages(cand)
        wt = (cand.get('wiki_title') or '').strip()
        if wt:
            enrich_from_wiki(cand, pages, wt)
            if sum(1 for p in pages.values() if p['status'] == 'ok' and len(p['text']) > 400) < 2:
                # pk 2026-12-04: model-invented URLs 404 (6 candidates lost across runs
                # 47240115450/47245807419). Fall back to the article's remaining real
                # reference links outside the preferred domains; gates judge them as usual.
                before = set(pages)
                enrich_from_wiki(cand, pages, wt, domains=None, limit=8)
                cand['url_fallback'] = [u for u in pages
                                        if u not in before and pages[u]['status'] == 'ok' and len(pages[u]['text']) > 400]
        _append_ok_sources(cand, pages)  # also runs when there is no wiki_title (existing behavior)
        P = extract_quotes(cand, pages)
        if P:
            rejected.append({'id': cand.get('id'), 'stage': 'extraction', 'reasons': P})
            continue
        P = audit_fact(cand)
        if P:
            rejected.append({'id': cand.get('id'), 'stage': 'offline-audit', 'reasons': P})
            continue
        E = live_problems(cand, pages)
        if E:
            rejected.append({'id': cand.get('id'), 'stage': 'live-evidence', 'reasons': E[:8]})
            continue
        W = writable_problems(cand, pages)
        if W:
            rejected.append({'id': cand.get('id'), 'stage': 'writable', 'reasons': W})
            continue
        cand['category'] = cand.get('category') or 'science'
        cand['discovered'] = True
        cand['note'] = ('Discovered automatically %s (pk 2026-12-01 "it should pick automatically any topic"). '
                        'Quotes extracted verbatim from live-fetched pages and verified by the same gates as a '
                        'hand-written pack fact. Provider: %s.'
                        % (datetime.datetime.utcnow().strftime('%Y-%m-%d'), (meta or {}).get('provider', '?')))
        accepted.append(cand)
    llm.save_log(outdir / 'discovery_llm_log.json')
    report = {'accepted': accepted, 'rejected': rejected, 'provider': (meta or {}).get('provider'),
              'model': (meta or {}).get('model'), 'capped_at': maxn,
              'note': 'Model proposes, live sources decide: every accepted fact passed the offline pack audit, the live evidence rules and the writable check (the same verbatim-span requirement the write stage applies), zero errors.'}
    (outdir / 'discovery.json').write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print('discovery: %d accepted, %d rejected -> %s' % (len(accepted), len(rejected), outdir / 'discovery.json'))
    if apply and accepted:
        pack['facts'] += accepted
        PACK.write_text(json.dumps(pack, indent=1, ensure_ascii=False))
        print('appended to fact_pack.json:', ', '.join(c['id'] for c in accepted))
    return accepted


if __name__ == '__main__':
    outdir = Path(sys.argv[sys.argv.index('--out') + 1]) if '--out' in sys.argv else Path('new-story')
    maxn = int(sys.argv[sys.argv.index('--max') + 1]) if '--max' in sys.argv else 6
    discover(outdir, maxn=maxn, apply='--apply' in sys.argv)
