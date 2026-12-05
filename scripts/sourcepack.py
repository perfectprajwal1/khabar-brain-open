"""Fetch the public pages of one source-pack topic as plain text. No Gemini, no key.
fetch_topic(entry) -> [{publisher, url, text}]. Wikipedia uses the REST summary API (JSON extract)."""
import json, re, time, urllib.error, urllib.request
from html.parser import HTMLParser

# Wikimedia policy: a descriptive agent with a contact route gets normal treatment;
# bare agents and browsers-on-CI-IPs get throttled first (run 47094857145 died on a
# Wikipedia 429). One polite Retry-After retry, Wikimedia domains only, then raise
# unchanged so the stop-on-source-limit rule still fires.
UA = {'User-Agent': 'KhabarBrain/1.0 (https://github.com/perfectprajwal1/khabar-brain-open; contact via repo issues)'}
MAXC = 7000
_WIKIMEDIA = ('wikipedia.org', 'wikimedia.org', 'wikidata.org')


class T(HTMLParser):
    SKIP = {'script', 'style', 'noscript', 'nav', 'header', 'footer', 'svg', 'form', 'button'}

    def __init__(self):
        super().__init__(); self.o = []; self.d = 0

    def handle_starttag(self, t, a):
        if t in self.SKIP: self.d += 1
        if t in ('p', 'li', 'h1', 'h2', 'h3', 'br', 'div', 'tr'): self.o.append('\n')

    def handle_endtag(self, t):
        if t in self.SKIP and self.d: self.d -= 1

    def handle_data(self, s):
        if not self.d: self.o.append(s)


def norm(s):
    return re.sub(r'\s+', ' ', s).strip()


# Provenance trail for archived fetches: every Wayback rescue is appended here and the
# caller logs it, so the evidence chain always names where the quoted text actually came from.
FALLBACKS = []


def _wayback(url):
    """Latest good Wayback Machine snapshot of the same URL (free availability API, no key).
    Returns (raw, timestamp, snapshot_url) or None. The quote checks then run verbatim against
    the archived copy of the exact source URL; provenance is recorded in FALLBACKS."""
    import urllib.parse
    try:
        api = 'https://archive.org/wayback/available?url=' + urllib.parse.quote(url, safe='')
        with urllib.request.urlopen(urllib.request.Request(api, headers=UA), timeout=20) as r:
            d = json.loads(r.read().decode('utf-8', 'replace'))
        snap = (d.get('archived_snapshots') or {}).get('closest') or {}
        if not (snap.get('available') and str(snap.get('status')) == '200' and snap.get('url')):
            return None
        with urllib.request.urlopen(urllib.request.Request(snap['url'], headers=UA), timeout=30) as r:
            raw = r.read().decode('utf-8', 'replace')
        FALLBACKS.append({'url': url, 'via': 'wayback', 'snapshot': snap['url'],
                          'snapshot_ts': snap.get('timestamp', '')})
        return raw
    except Exception:
        return None


def get(url, _retried=False):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            return r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        if e.code in (429, 503) and not _retried and any(d in url for d in _WIKIMEDIA):
            # Polite backoff stays Wikimedia-only (their policy invites descriptive agents;
            # retrying throttles on arbitrary domains from CI IPs risks a runner-IP ban).
            # Other domains' failures fall through to the Wayback snapshot below.
            try:
                v = float(e.headers.get('Retry-After') or 5)
                # clamp: a negative or NaN Retry-After would make time.sleep raise
                # ValueError, crashing the run with the wrong exception type (GLM review)
                wait = max(0.0, min(v, 30)) if v == v else 5
            except (TypeError, ValueError):
                wait = 5
            time.sleep(wait)
            return get(url, _retried=True)
        archived = _wayback(url)
        if archived is not None:
            return archived
        raise
    except urllib.error.URLError:
        archived = _wayback(url)
        if archived is not None:
            return archived
        raise


def page_text_from_raw(url, raw, min_line=25):
    """Raw response body -> readable page text. Wikipedia API URLs return JSON, not HTML:
    parse the extract so quotes with non-ASCII characters or double quotes match verbatim
    (the old HTML-only path left JSON escapes like \\u2044 and \\" in the text, and every
    pack quote containing those characters failed the live verbatim check)."""
    if 'wikipedia.org/w/api.php' in url:
        d = json.loads(raw)
        return re.sub(r'\s+', ' ', ' '.join(p.get('extract', '') for p in d.get('query', {}).get('pages', {}).values())).strip()
    p = T(); p.feed(raw)
    return re.sub(r'\s+', ' ', ' '.join(norm(x) for x in ''.join(p.o).split('\n') if len(norm(x)) > min_line))


def fetch_topic(entry):
    out = []
    for s in entry['sources']:
        raw = get(s['url'])
        if '/api/rest_v1/' in s['url']:
            d = json.loads(raw); text = norm(d.get('extract', ''))
        else:
            p = T(); p.feed(raw)
            lines = [norm(x) for x in ''.join(p.o).split('\n')]
            text = ' '.join(x for x in lines if len(x) > 40)   # keep real sentences, drop menu crumbs
        out.append({'publisher': s['publisher'], 'url': s.get('page', s['url']), 'fetched_url': s['url'], 'text': text[:MAXC]})
    return out
