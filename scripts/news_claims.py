"""Claim ledger for the news path: two publishers' bodies -> claims with verbatim quotes.

Why this does not reuse claim_from_quote.build_ledger
----------------------------------------------------
The existing ledger is built on validator/strict_evidence.tokens, which matches
`[a-z]+|\\d+` only. Nepali text tokenizes to NOTHING:

    >>> tokens('राप्रपाको महाधिवेशन आजदेखि')   -> []

so full_quote_support answers 'Empty claim' and every Nepali claim is refused by the
gate before it starts. That is correct behaviour for an English pack and useless for
a Nepali reel, so this module carries its own Devanagari tokenizer and span matcher.
It does not change any gate: it produces the same ledger shape brain.py consumes, and
the claim text is still a verbatim token span present in both publishers' quotes, so a
claim can only exist when the two articles really do state it in the same words.

What it does when two articles word the same event differently
-------------------------------------------------------------
Nothing is invented. If the two bodies share no contiguous span of MIN_SPAN_TOKENS
words, the result is None plus a reason, and `overlap_report` says how close they got
(word overlap on their closest sentence pair). A paraphrase pair is reported as
`shared_span=0, best_overlap=0.42` rather than being turned into a claim by guesswork.
"""
import re

MIN_SPAN_TOKENS = 5
MAX_CLAIMS = 8

# Devanagari letters (with the usual combining marks), Latin words, and numbers in
# either script. A danda, comma or bracket is a separator, never part of a token.
_TOKEN = re.compile(r"[\u0900-\u097F]+|[A-Za-z]+(?:'[A-Za-z]+)?|[0-9\u0966-\u096F]+(?:\.[0-9]+)?")
_SENT_SPLIT = re.compile(r"(?<=[।?!])\s+|\n+")


def tokens(text):
    return _TOKEN.findall((text or "").lower())


MAX_QUOTE = 200
MIN_QUOTE = 20


def sentences(text):
    """Bounded sentences. Every quote must sit inside the gate's 20..220 character window, and a long paragraph is
    cut at a space so it stays verbatim: measured 2026-12-12, the gate refused 'quote length 323 outside 20 to 220'
    on a page whose paragraphs are long."""
    out = []
    for chunk in _SENT_SPLIT.split((text or "").strip()):
        chunk = " ".join(chunk.split())
        while len(chunk) > MAX_QUOTE:
            cut = chunk.rfind(" ", 0, MAX_QUOTE)
            if cut < 60:
                cut = MAX_QUOTE
            out.append(chunk[:cut].strip())
            chunk = chunk[cut:].strip()
        if chunk:
            out.append(chunk)
    merged = []
    for c in out:
        if merged and len(c) < MIN_QUOTE and len(merged[-1]) + 1 + len(c) <= MAX_QUOTE:
            merged[-1] = merged[-1] + " " + c
        else:
            merged.append(c)
    return [c for c in merged if len(c) >= MIN_QUOTE]


def _longest_shared_span(a_toks, b_toks):
    """Longest contiguous token run present in both. Returns the run (list of tokens)."""
    if not a_toks or not b_toks:
        return []
    b_pairs = set(zip(b_toks, b_toks[1:]))
    best = []
    for i in range(len(a_toks)):
        for j in range(i + MIN_SPAN_TOKENS, min(len(a_toks), i + 60) + 1):
            run = a_toks[i:j]
            if len(run) <= len(best):
                continue
            if all(p in b_pairs for p in zip(run, run[1:])):
                best = run
    return best


def _slice(text, run):
    """The original-text substring covering `run`, so punctuation and digits survive."""
    if not run:
        return None
    words = run
    pattern = re.compile(r"[\u0900-\u097F]+|[A-Za-z]+(?:'[A-Za-z]+)?|[0-9\u0966-\u096F]+(?:\.[0-9]+)?")
    matches = list(pattern.finditer(text or ""))
    toks = [m.group(0).lower() for m in matches]
    n = len(words)
    for i in range(len(toks) - n + 1):
        if toks[i:i + n] == words:
            return text[matches[i].start():matches[i + n - 1].end()]
    return None


def overlap(a, b):
    """Token-set overlap of two sentences, 0..1. Used only to describe how close a
    paraphrase pair came, never to accept a claim."""
    ta, tb = set(tokens(a)), set(tokens(b))
    if not ta or not tb:
        return 0.0
    return round(len(ta & tb) / max(1, min(len(ta), len(tb))), 3)


def build_ledger(topic, first, second, min_tokens=MIN_SPAN_TOKENS, max_claims=MAX_CLAIMS):
    """first/second: {'publisher','url','text'}. Returns {'topic','claims',...} or
    {'topic','claims':[], 'refused': reason, 'overlap_report': {...}}."""
    if not (first or {}).get("text") or not (second or {}).get("text"):
        return {"topic": topic, "claims": [],
                "refused": "one of the two bodies is empty; nothing to cross-check"}

    sents_a = [(s, tokens(s)) for s in sentences(first["text"])]
    sents_b = [(s, tokens(s)) for s in sentences(second["text"])]

    claims, seen = [], set()
    best_overlap, best_pair = 0.0, None
    for sa, ta in sents_a:
        for sb, tb in sents_b:
            ov = overlap(sa, sb)
            if ov > best_overlap:
                best_overlap, best_pair = ov, (sa, sb)
            run = _longest_shared_span(ta, tb)
            if len(run) < min_tokens or len(claims) >= max_claims:
                continue
            text = _slice(sa, run) or " ".join(run)
            key = " ".join(tokens(text))
            if key in seen:
                continue
            seen.add(key)
            # The claim must pass the production evidence gate in the same lane the pack path uses: the proposition
            # verbatim in BOTH publishers' quotes. A span the two only nearly share (a typo, an inflected verb) is
            # not a claim, and the news path calls the strict lane and nothing else.
            from strict_evidence import full_quote_support, full_quote_support_paraphrase
            from fact_rules import evidence_lane
            if evidence_lane() == 'paraphrase':
                # pk 2026-12-09 "Loosen it": the two sources together cover the claim, so a proposition one states and
                # the other supports in other words counts. Numbers and negation still bite.
                if full_quote_support_paraphrase(text, [sa, sb], min_quotes=1, allow_reorder=True, topic=topic):
                    continue
            elif full_quote_support(text, [sa, sb], min_quotes=2):
                continue
            # The evidence stage also refuses a numeric claim when the two publishers' sentences disagree on
            # numbers (claim_disagreement: 8,198 voters vs 17,000 voters around the same 5,945 votes - measured
            # 2026-12-12, that refusal is what stopped the first real build at evidence C02). Apply it here, so the
            # pack only carries claims that survive the build instead of dying at evidence.
            # The writer stage refuses a fact whose claims share no content word with the topic ("the reel would
            # promise one thing and prove another", M01). A party name is not proof of the headline, so a claim that
            # shares nothing with the topic never enters the pack.
            # Nepali inflects at the end of a word (राप्रपा / राप्रपाको), so the comparison is on a four-character
            # stem, not the whole token.
            topic_terms = {t[:4] for t in tokens(topic) if len(t) >= 4}
            if topic_terms and not (topic_terms & {t[:4] for t in tokens(text) if len(t) >= 4}):
                continue
            from claim_disagreement import signature
            if signature(text) and len({frozenset(signature(s)) for s in (sa, sb)}) > 1:
                continue
            claims.append({"id": "c%d" % (len(claims) + 1), "text": text, "sources": [
                {"publisher": first.get("publisher", ""), "url": first.get("url", ""), "quote": sa},
                {"publisher": second.get("publisher", ""), "url": second.get("url", ""), "quote": sb},
            ]})

    claims.sort(key=lambda c: -len(tokens(c["text"])))
    for i, c in enumerate(claims):
        c["id"] = "c%d" % (i + 1)

    out = {"topic": topic, "claims": claims,
           "shared_span_words": [len(tokens(c["text"])) for c in claims],
           "overlap_report": {"best_overlap": best_overlap,
                              "closest_pair": list(best_pair) if best_pair else None}}
    if not claims:
        out["refused"] = ("no %d-word span appears in both publishers' sentences "
                          "(closest sentence pair shares %.0f%% of its words)"
                          % (min_tokens, 100 * best_overlap))
    return out


# ---------------------------------------------------------------------------------------------------------------
# The mining stage (2026-12-12).
#
# Measured, on the RPP convention story both publishers carried: build_ledger() returned TWO claims, and both were
# noun phrases, not propositions - "राष्ट्रिय प्रजातन्त्र पार्टी (राप्रपा) को" and "अध्यक्ष राजेन्द्र लिङ्देनले
# राजनीतिक प्रतिवेदन". The story was not thin; the extractor was. build_ledger looks for the longest token run two
# publishers happen to share, and for two articles about one event the longest shared run is usually the name of the
# thing the event is about, so the ledger filled with names and the body-supply check refused the topic for want of
# propositions.
#
# This stage keeps every rule and changes the unit. A proposition is a WHOLE SENTENCE from one publisher's page,
# and it enters the ledger only when a second publisher's page also carries it under the lane's own support rule -
# the same full_quote_support / full_quote_support_paraphrase the gate will judge it with, so the pack cannot carry
# something the gate would later refuse. Numbers, negation, the two-publisher minimum, the topic-stem rule and the
# number-disagreement rule are unchanged; nothing is invented and nothing is widened.
#
# One sentence per proposition, so a page that states five things yields up to five, which is what the writer
# needed. A story that yields two still yields two and is still refused.
# ---------------------------------------------------------------------------------------------------------------

# Page furniture, not propositions: the headline repeated at the top, the byline, the site's own brand, the
# "Generated by ... AI" note, and the related-links strip at the bottom. A sentence carrying the publisher's own
# name is furniture: the article body does not name its own site. Measured on both RPP pages - this is what
# separated the 14 candidate sentences from the ~10 that are actually the story.
CHROME_MARKERS = ('generated by', 'संवाददाता', '::', 'सम्बन्धित समाचार', 'तपाईंलाई मन पर्ने',
                  'onlinekhabar', 'online khabar', 'अनलाइनखबर', 'setopati', 'सेतोपाटी', 'kathmandupost',
                  'bbc nepali', 'ratopati', 'रातोपाटी', "nepal's first 24-hour")


def is_chrome(sentence, publisher='', topic=''):
    """True when a sentence is page furniture rather than something the article states.

    Three shapes, all measured on live pages: the publisher's own name (an article body does not name the site that
    carries it), the known masthead/byline/related-links markers, and the headline repeated with something else
    glued onto it - "मोटरसाइकल दुर्घटनामा चालकको मृत्यु ६ पटक म्याद थप्दा पनि बेनी-दरवाङ सडक अधुरै" is a
    headline plus an unrelated link, and it was the only sentence that survived the first mining pass that was not
    about the story at all."""
    low = (sentence or '').lower()
    if (publisher or '').strip() and publisher.strip().lower() in low:
        return True
    if any(m in low for m in CHROME_MARKERS):
        return True
    if topic:
        from fact_rules import norm
        nt, ns = norm(topic), norm(sentence)
        if nt and nt in ns and len(ns) > len(nt) + 30:
            return True
    return False


def _is_another_headline(sentence, titles, floor=0.5):
    """True when a sentence is another story's headline, i.e. a nav link that came along with the page text."""
    mine = {t[:4] for t in tokens(sentence) if len(t) >= 4}
    if not mine:
        return False
    for title in titles:
        theirs = {t[:4] for t in tokens(title) if len(t) >= 4}
        if theirs and len(mine & theirs) / len(mine | theirs) >= floor:
            return True
    return False


def _supports(claim, quotes, lane):
    """The gate's own support test, so a mined claim is one the gate will accept."""
    from strict_evidence import full_quote_support, full_quote_support_paraphrase
    if lane == 'paraphrase':
        return not full_quote_support_paraphrase(claim, quotes, min_quotes=2, allow_reorder=True, topic='')
    return not full_quote_support(claim, quotes, min_quotes=2)


def _distinct_wording(claim, other):
    """The gate refuses two sources that word a claim almost identically ("one may copy the other"), so a partner
    that is a near-copy is not a second source. Same threshold the gate uses, applied here so the pack cannot carry
    a claim the gate will throw out."""
    import difflib
    from fact_rules import norm
    return difflib.SequenceMatcher(None, norm(claim), norm(other)).ratio() <= 0.8


def mine_ledger(topic, pages, lane=None, max_claims=MAX_CLAIMS, verify=None, other_titles=()):
    """pages: [{'publisher','url','text'}]. Returns the ledger shape brain.py consumes, claims as whole sentences.

    Each claim is a sentence from one publisher that a second, independent publisher's page also carries. The
    second publisher's best-matching sentence travels with it as its second quote, so the gate has two sources to
    check exactly as it does for build_ledger.

    verify: {url: text} from a SECOND, fresh fetch of the same pages. A claim that cannot be found twice is not a
    claim: measured 2026-12-12, run 48935115962 died at evidence with three ratopati quotes missing from the page the
    run itself fetched, because the extraction the pack was built from carried the article's title and nav and the
    run's did not. When verify is given, both quotes must appear in it too, so the pack cannot carry a sentence that
    only one of two fetches produced.

    other_titles: the titles of the OTHER stories in today's feeds. A page's text carries its own nav strip, and that
    strip is other outlets' headlines - measured 2026-12-12, run 48936343088, where the miner took
    "पिउँदिन भन्दाभन्दै पिलायो साथीले गीतमा वकिलको डान्स भाइरल" as a proposition about the Home Minister. A sentence
    that IS another story's headline is a link, not a proposition, and it is dropped here. This is what makes a quote
    come from the article rather than from whatever else the page holds.
    """
    from fact_rules import evidence_lane
    from claim_disagreement import signature
    lane = lane or evidence_lane()
    live = [p for p in pages if (p or {}).get('text') and (p or {}).get('url')]
    if len(live) < 2:
        return {"topic": topic, "claims": [],
                "refused": "a claim needs two independent publishers' pages; got %d" % len(live)}

    sents = [(p, sentences(p['text'])) for p in live]
    topic_terms = {t[:4] for t in tokens(topic) if len(t) >= 4}
    claims, seen = [], set()
    for page, mine in sents:
        for sentence in mine:
            if is_chrome(sentence, page.get('publisher'), topic):
                continue
            if other_titles and _is_another_headline(sentence, other_titles):
                continue
            if topic_terms and not (topic_terms & {t[:4] for t in tokens(sentence) if len(t) >= 4}):
                continue
            key = " ".join(tokens(sentence))
            if key in seen:
                continue
            mine_toks = set(tokens(sentence))
            partner = None
            for other, theirs in sents:
                if other is page:
                    continue
                for candidate in theirs:
                    if len(mine_toks & set(tokens(candidate))) < 3:
                        continue
                    # The partner quote needs the same furniture filter as the claim itself: measured 2026-12-12,
                    # run 48937209472, where an article's own title line off ratopati's nav was attached as the
                    # SECOND source's quote and the gate could not find it in the article.
                    if is_chrome(candidate, other.get('publisher'), topic):
                        continue
                    if other_titles and _is_another_headline(candidate, other_titles):
                        continue
                    if _supports(sentence, [sentence, candidate], lane) and _distinct_wording(sentence, candidate):
                        partner = (other, candidate)
                        break
                if partner:
                    break
            if not partner:
                continue
            other, candidate = partner
            if verify is not None:
                from fact_rules import norm
                if norm(sentence) not in norm((verify.get(page.get("url")) or "")):
                    continue
                if norm(candidate) not in norm((verify.get(other.get("url")) or "")):
                    continue
            if signature(sentence) and len({frozenset(signature(s)) for s in (sentence, candidate)}) > 1:
                continue
            # Two publishers wording one proposition give two sentences; the reel needs propositions, not two
            # versions of the same one. Same idea as topic_supply's distinct count, applied at the source.
            if any(len(mine_toks & set(tokens(c["text"]))) / max(1, len(mine_toks | set(tokens(c["text"])))) > 0.8
                   for c in claims):
                continue
            seen.add(key)
            claims.append({"id": "c%d" % (len(claims) + 1), "text": sentence, "sources": [
                {"publisher": page.get("publisher", ""), "url": page["url"], "quote": sentence},
                {"publisher": other.get("publisher", ""), "url": other["url"], "quote": candidate},
            ]})
            if len(claims) >= max_claims:
                break
        if len(claims) >= max_claims:
            break

    claims.sort(key=lambda c: -len(tokens(c["text"])))
    for i, c in enumerate(claims):
        c["id"] = "c%d" % (i + 1)
    out = {"topic": topic, "claims": claims, "lane": lane, "method": "sentences",
           "shared_span_words": [len(tokens(c["text"])) for c in claims]}
    if not claims:
        out["refused"] = ("no sentence from one publisher is carried by another publisher's page "
                          "(lane %s)" % lane)
    return out
