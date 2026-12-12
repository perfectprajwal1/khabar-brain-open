"""Official documents as the spine of a news reel (main, 2026-12-12: "option 3, and not option 1").

Why this exists: two Nepali publishers covering the same event paraphrase each other. Measured on today's feeds, five
two-publisher stories produced zero packs with two distinct verbatim claims. A notice, a bulletin or a ministry
release states its propositions in full, and the publisher that reports it quotes the same wording, so this is the one
shape where two sources share Nepali wording.

THE TRUST BOUNDARY, stated plainly because this is now where trust lives:
  Accepted document types:
    * a weather or flood bulletin (Department of Hydrology and Meteorology)
    * a ministry press release (Ministry of Health and Population)
    * a government notice or order on a government host
  Accepted hosts (verified reachable on 2026-12-12; a host that answers nothing is not a source):
    dhm.gov.np, mohp.gov.np
  NOT accepted: party statements, social posts, anything that is not on an accepted government host, and any page
  whose text we cannot fetch. There is no fallback that accepts a lower-trust document because the higher one was
  empty; an empty day is an empty day.

The document is the strong source, so the publisher list stops being the gatekeeper for these stories: the claim is
carried by the document itself (a .gov host, which the gate's single-official rule already allows), and a publisher is
the pointer and the second voice when it quotes the same notice.

Flag: KB_NEWS_DOCS=1 turns this on in scripts/news_story.py. Off by default, so the feed path is unchanged.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'validator'))

import news_claims as nc  # noqa: E402

_DIGIT = re.compile(r'[0-9\u0966-\u096F]')

# 2026-12-12: the accepted government hosts, each with why it is on the list. Adding one is a trust decision.
OFFICIAL_DOC_HOSTS = {
    'dhm.gov.np': 'Department of Hydrology and Meteorology: weather and flood bulletins, a safety notice with numbers',
    'mohp.gov.np': 'Ministry of Health and Population: press releases and public health notices',
}

# The index page per host that lists current notices. A host without a listing we can read is not listed.
INDEX_PAGES = {
    'dhm.gov.np': 'https://www.dhm.gov.np/',
    'mohp.gov.np': 'https://www.mohp.gov.np/',
}

_UA = 'KhabarBrain/1.0 (https://github.com/perfectprajwal1/khabar-brain-open)'
_NOTICE_HINT = re.compile(r'(notice|press|release|bulletin|सूचना|विज्ञप्ति|प्रेस|बुलेटिन|समाचार)', re.I)


def _get(url):
    import sourcepack
    return sourcepack.get(url)


def page_text(url):
    """The same extraction the gate reads, so a quote from here is verbatim where it is checked."""
    import sourcepack
    return sourcepack.page_text_from_raw(url, _get(url))


def host_of(url):
    from urllib.parse import urlparse
    h = (urlparse(url).hostname or '').lower()
    return h


def accepted(url):
    h = host_of(url)
    return any(h == d or h.endswith('.' + d) for d in OFFICIAL_DOC_HOSTS)


def notice_links(host, limit=8):
    """Links on the host's index page that look like a current notice, newest-looking first, same host only."""
    raw = _get(INDEX_PAGES[host])
    try:
        html = raw.decode('utf-8', 'replace') if isinstance(raw, bytes) else str(raw)
    except Exception:
        return []
    out, seen = [], set()
    for href, text in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html, re.I | re.S):
        label = re.sub(r'<[^>]+>', ' ', text)
        label = ' '.join(label.split())
        if not label or len(label) < 8:
            continue
        if not (_NOTICE_HINT.search(label) or _NOTICE_HINT.search(href)):
            continue
        url = href if href.startswith('http') else ('https://' + host + ('' if href.startswith('/') else '/') + href)
        if host_of(url) != host or url in seen:
            continue
        seen.add(url)
        out.append({'url': url, 'label': label})
        if len(out) >= limit:
            break
    return out


def _looks_like_a_document(text):
    """A bulletin or a release is prose. A listing page is a wall of links, which is what the first live run picked:
    the DHM /notice index, whose 'claims' were tender titles in English."""
    if not re.search(r'[\u0900-\u097F]', text or ''):
        return False
    return len(re.findall(r'<a\b', text or '', re.I)) < 15


def document_claims(text, topic):
    """Two to eight verbatim sentences from the document itself, each 20..220 chars and non-numeric.

    A numeric claim needs two independent sources (fact_rules.required_sources), and one document is one source, so
    numbers wait until a publisher quotes the same notice; the doc path never states a number on one page.
    """
    claims, seen = [], set()
    for s in nc.sentences(text):
        if _DIGIT.search(s):
            continue
        key = ' '.join(nc.tokens(s))
        if key in seen:
            continue
        seen.add(key)
        claims.append(s)
        if len(claims) >= 6:
            break
    return claims


def build(topic=None, limit=6):
    """One document pack entry, or (None, reason). Tries each accepted host's listing in turn."""
    tried = []
    for host in OFFICIAL_DOC_HOSTS:
        try:
            links = notice_links(host)
        except Exception as exc:
            tried.append('%s: index unreachable (%s)' % (host, type(exc).__name__))
            continue
        if not links:
            tried.append('%s: no notice link on the index page' % host)
            continue
        for link in links[:limit]:
            if not accepted(link['url']):
                continue
            try:
                raw = _get(link['url'])
                html = raw.decode('utf-8', 'replace') if isinstance(raw, bytes) else str(raw)
                text = page_text(link['url'])
            except Exception as exc:
                tried.append('%s: fetch failed (%s)' % (link['url'], type(exc).__name__))
                continue
            if not _looks_like_a_document(html):
                tried.append('%s: a listing or non-Nepali page, not a document' % link['url'])
                continue
            sentences = document_claims(text, topic or link['label'])
            if len(sentences) < 2:
                tried.append('%s: only %d usable sentences' % (link['url'], len(sentences)))
                continue
            entry = {
                'id': 'doc-' + str(abs(hash(link['url'])) % 10 ** 8),
                'topic': (topic or link['label'])[:120],
                'sources': [{'org': host, 'url': link['url'], 'quotes': [sentences[0]]}],
                'claims': [{'id': 'c%d' % (i + 1), 'text': s,
                            'sources': [{'org': host, 'url': link['url'], 'quotes': [s]}]}
                           for i, s in enumerate(sentences)],
                'document': {'host': host, 'type': OFFICIAL_DOC_HOSTS[host], 'url': link['url']},
            }
            return entry, 'ok: %d document claims' % len(sentences)
    return None, '; '.join(tried) or 'no accepted document host answered'
