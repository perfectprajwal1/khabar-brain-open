"""Source-text markup stripping (pk 2026-12-09, via main: "==== Volcanism ====" must be
structurally impossible, not filtered late).

Run 48266617582 (Io) shipped a hook and TikTok caption reading
"==== Volcanism ==== The tidal heating produced?" because the Wikipedia section marker
was carried in the fetched page text and in the fact's claim text, and the composer only
stripped it from body lines. Stripping now happens at the source, before anything can
reach a claim, a quote, a script line or the caption.
"""
import re

_WIKI_HEADING = re.compile(r'=+\s*[^=\n]{0,80}?\s*=+')      # == Volcanism ==, ==== Foo ====
_LEAD_EQ = re.compile(r'^\s*=+\s*')
_TRAIL_EQ = re.compile(r'\s*=+\s*$')
_EDIT_MARK = re.compile(r'\[\s*(?:edit|स्रोत सम्पादन)\s*\]', re.I)


def strip_markup(text):
    """Remove wiki section-heading markup and [edit] markers. Only ever drops markup
    characters; the remaining words stay verbatim so quote support is untouched."""
    if not isinstance(text, str) or not text:
        return text
    out = _WIKI_HEADING.sub(' ', text)
    out = _LEAD_EQ.sub('', out)
    out = _TRAIL_EQ.sub('', out)
    out = _EDIT_MARK.sub(' ', out)
    if '=' in out:
        # a stray '=' run is markup by definition; a spoken fact never contains one
        out = re.sub(r'=+', ' ', out)
    return re.sub(r'[ \t]{2,}', ' ', out).strip()


def clean_fact(fact):
    """Strip markup from a fact's topic, claim texts and every quote, in place copy."""
    if not isinstance(fact, dict):
        return fact
    f = dict(fact)
    f['topic'] = strip_markup(f.get('topic', ''))
    claims = []
    for c in f.get('claims', []) or []:
        c2 = dict(c)
        c2['text'] = strip_markup(c.get('text', ''))
        srcs = []
        for s in c.get('sources', []) or []:
            s2 = dict(s)
            if 'quote' in s2:
                if s2.get('quote'):
                    s2['quote'] = strip_markup(s2['quote'])
                if s2.get('quotes'):
                    s2['quotes'] = [strip_markup(q) for q in s2['quotes']]
            if s2.get('quotes'):
                s2['quotes'] = [strip_markup(q) for q in s2['quotes']]
            srcs.append(s2)
        c2['sources'] = srcs
        claims.append(c2)
    f['claims'] = claims
    return f


def clean_pages(pages):
    """Strip markup from fetched page text before any quote or claim is drawn from it."""
    return [dict(p, text=strip_markup(p.get('text', ''))) for p in pages]
