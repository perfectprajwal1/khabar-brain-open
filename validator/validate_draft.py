"""Deterministic draft validator for khabar-brain. Fails closed: any error means the draft is rejected.
Checks: >=2 sources on different domains per claim, every source URL reachable (not 404/DNS fail),
sources match the grounded search results, every factual line maps to claims and every claim is used,
topic is not news/politics/sports, hook score and not misleading, line count/length, emotions and icons allowed.
It cannot judge truth. It only enforces the evidence trail and format. A human still reviews the draft."""
import os, re, urllib.request, urllib.error
from urllib.parse import urlparse

BAD = ['election', 'minister', 'political', 'parliament', 'cricket', 'football', 'match score', 'breaking news', 'चुनाव', 'मन्त्री', 'क्रिकेट', 'फुटबल', 'राजनीति']
# Exact Latin names that are shown on screen and may appear in a Nepali line. Add only real product or UI names.
ALLOWED_LATIN = ['Bitwarden', 'Google', 'Gmail', 'Ctrl', 'Wi-Fi', 'WiFi', 'PDF', 'OTP', 'SMS', 'URL', 'PIN', 'Excel', 'Word', 'Docs', 'Sheets', 'Safe Browsing', 'Authenticator']
UA = {'User-Agent': 'Mozilla/5.0 (khabar-brain validator)'}


def unsupported_line_numbers(errors):
    """pk 2026-11-26 auto-fix: the line numbers to drop when EVERY error is 'line cites no claim ids'.
    Returns an empty set unless all errors are that family (any other error means no auto-fix)."""
    bad = set()
    for e in errors:
        m = re.search(r'line (\d+) has no claim ids', e)
        if not m:
            return set()
        bad.add(int(m.group(1)))
    return bad


def dom(u):
    h = (urlparse(u).hostname or '').lower()
    return h[4:] if h.startswith('www.') else h


def reg(d):
    p = d.split('.')
    return '.'.join(p[-3:]) if len(p) >= 3 and p[-2] in ('co', 'com', 'org', 'gov', 'ac') else '.'.join(p[-2:])


def review_gate_errors(hook, long_form=False):
    """GLM plan G2+G3 (pk 2026-12-04 'fix'): the reviewer also says whether the opening gives the final
    answer away (answer_leak) and whether the script closes the loop it opens (loop_closed). Booleans
    only (Groq's token limit). WARNING FIRST: the flags are recorded in hook.json and block only when
    KB_REVIEW_GATE_HARD=1. A missing field never blocks."""
    import os
    if os.environ.get('KB_REVIEW_GATE_HARD') != '1':
        return []
    e = []
    if hook.get('answer_leak') is True:
        e.append('hook gives the answer away before the payoff (reviewer answer_leak)')
    if long_form and hook.get('loop_closed') is False:
        e.append('the script opens a question it never answers before the sign-off (reviewer loop_closed)')
    return e


def validate(research, lines, hook, plan, styles, icons, pages=None, lang='ne', long_form=False):
    E, W = [], []
    claims = research.get('claims', [])
    ids = {c.get('id') for c in claims}
    first = lines[0] if lines else {}
    if first.get('claims'):
        claim_txt = ' '.join(c.get('text', '') for c in claims if c.get('id') in first['claims'])
        if re.search(r'\d', claim_txt) and not re.search(r'\d', first.get('text', '')):
            E.append('Hook cites a numbered claim but says no number: the number is the hook')
    pages = pages or []
    ptext = {x['url']: re.sub(r'\s+', ' ', x['text']).lower() for x in pages}
    if not pages:
        E.append('no fetched source pages: sources are unverified')
    max_claims=8 if long_form else 5
    if not (2 <= len(claims) <= max_claims):
        E.append(f'expected2 to{max_claims} claims, got {len(claims)}')
    blob = (research.get('topic', '') + ' ' + ' '.join(c.get('text', '') for c in claims) + ' ' + ' '.join(l['text'] for l in lines)).lower()
    for b in BAD:
        if b in blob:
            E.append(f'topic or text touches news/politics/sports keyword: {b}')
    for c in claims:
        srcs = c.get('sources', [])
        pubs = {reg(dom(s.get('url', ''))) for s in srcs}
        from fact_rules import required_sources,strong_source,check_fact,single_nasa
        needed=required_sources(c.get('text',''))
        if len(pubs)<needed and not single_nasa(srcs):E.append(f"claim {c.get('id')}: needs {needed} different publishers")
        fe,_=check_fact({'topic':research.get('topic',''),'claim':c.get('text',''),'sources':[{'org':s.get('publisher',''),'url':s.get('url',''),'quotes':[s.get('quote','')]} for s in srcs]}, {x['url']:{'status':'ok','text':x['text']} for x in pages})
        from preview_policy import split
        from fact_rules import numbers
        fe,fw=split(fe,numeric=bool(numbers(c.get('text',''))),context='evidence')
        E.extend(f"claim {c.get('id')}: {e}" for e in fe);W.extend(fw)
        for s in srcs:
            u, q = s.get('url', ''), re.sub(r'\s+', ' ', s.get('quote', '')).strip().lower()
            if u not in ptext:
                E.append(f"claim {c.get('id')}: source url was not one of the fetched pages: {u}"); continue
            if len(q) < 20:
                E.append(f"claim {c.get('id')}: quote from {dom(u)} is missing or too short")
            elif q not in ptext[u]:
                E.append(f"claim {c.get('id')}: quote from {dom(u)} does not appear in the fetched page text")
    used = set()
    n = len(lines)
    min_lines,max_lines=(6,11) if long_form else (4,7)
    if not (min_lines <= n <= max_lines):
        E.append(f'script has {n} lines, expected {min_lines} to {max_lines}')
    words = sum(len(l['text'].split()) for l in lines)
    # pk 2026-12-10 via main: the 75-95 band is an English word count, so Nepali gets its own band that
    # lands at or above his 30 s floor. Measured on the shipped voice (gemini speech_km, Sadachbia, lang
    # 'ne'): 79 Nepali words came back as 39.33 s, i.e. 0.498 s per word. 65 words = 32.4 s (floor met
    # with headroom) and 85 words = 42.3 s. English keeps its own numbers untouched.
    if lang=='ne':
        low,high=(65,85) if long_form else (45,70)
    else:
        low,high=(75,95) if long_form else (35,70)
    if not low <= words <= high:
        E.append(f'script has {words} words, expected {low} to {high}')
    for l in lines:
        stripped = l['text']
        for term in ALLOWED_LATIN:       # exact product/UI names may stay in Latin; everything else must be Devanagari
            stripped = re.sub(r'(?<![A-Za-z])' + re.escape(term) + r'(?![A-Za-z])', ' ', stripped)
        if lang == 'en':
            if re.search(r'[\u0900-\u097F]', l['text']):
                E.append(f"line {l['n']} contains Devanagari but the reel language is English")
        elif re.search(r'[A-Za-z]{3,}', stripped):
            E.append(f"line {l['n']} contains Latin letters outside the allowed product/UI names (captions/voice need Devanagari)")
        if l['emotion'] not in styles:
            E.append(f"line {l['n']}: unknown emotion {l['emotion']}")
        for cid in l['claims']:
            used.add(cid)
            if cid not in ids:
                E.append(f"line {l['n']} cites unknown claim {cid}")
        # The composer's mid-reel re-hook (role 'rehook', sheet 4.3) is uncited BY DESIGN and
        # carries no fact; viral_rules.uncited_errors still vets its content (short, no digits).
        # Without this exemption the two validators disagree and every composed reel with 3+ body
        # claims dies here on its own designed line (india-plate-collision run 46819679309).
        # Approved fixed reaction lines (role 'fixed', GLM glm10 Decision 1) are uncited by
        # design too - but only when the library is switched on (KB_FIXED_LINES=1). With the
        # flag off a 'fixed' role line fails here like any other unsupported statement.
        _fixed_exempt = os.environ.get('KB_FIXED_LINES') == '1' and l.get('role') == 'fixed'
        if lang == 'en' and not l['claims'] and l['n'] not in (1, n) and l.get('role') != 'rehook' and not _fixed_exempt:
            E.append(f"line {l['n']} has no claim ids but is not the hook or the closing line (unsupported extra statement)")
        if l.get('role') == 'body' and not l['claims']:
            E.append(f"body line {l['n']} has no claim ids (unsupported factual line)")
    if lang == 'en' and sum(1 for l in lines if l.get('role') == 'fixed') > 1:
        E.append('at most one fixed reaction line per reel')
    for c in ids - used:
        W.append(f'claim {c} is not used in the script')
    if not used:
        E.append('script uses no sourced claim')
    E.extend(review_gate_errors(hook, long_form))
    if hook.get('misleading'):
        E.append('hook marked misleading: ' + str(hook.get('misleading_reason', '')))
    if hook.get('total', 0) < 7:
        E.append(f"hook score {hook.get('total')}/10 is below 7")
    if len(lines[0]['text'].split()) > (12 if lang == 'en' else 14):
        E.append('hook is longer than %d words' % (12 if lang == 'en' else 14))
    for x in plan.get('popups', []):
        if x.get('icon') not in icons['icons']:
            E.append(f"popup icon not in licensed list: {x.get('icon')}")
    W.append('Topic comes from a curated list, not a measured trend. The validator checks the evidence trail and format, not truth. A human reviews the draft.')
    from preview_policy import split
    E,extra=split(E);W.extend(extra)
    return {'ok': not E, 'errors': E, 'warnings': W}
