"""Idea cards for the funny/weird researcher. New file, dry-run only, touches no brain gate.
Tiers: TRUE_WEIRD (one good source, 'according to X' wording), FICTION (labeled 'what if', no numbers).
Reels are Nepali (pk 2026-12-08); this module emits idea cards, translation stays a Stage 2 step."""
import re, json, hashlib
from pathlib import Path
from urllib.parse import urlparse

DENY = ('reddit.com', 'quora.com', 'pinterest.', 'facebook.com', 'twitter.com', 'x.com', 'tiktok.com', 'youtube.com', 'blogspot.', 'medium.com', 'fandom.com', 'answers.com', 'wikihow.com', 'ranker.com', 'buzzfeed.com')
MAJOR = ('bbc.', 'nationalgeographic.com', 'smithsonianmag.com', 'britannica.com', 'nature.com', 'science.org', 'nasa.gov', 'nih.gov', 'ncbi.nlm.nih.gov', 'nytimes.com', 'theguardian.com', 'sciencedaily.com', 'newscientist.com', 'scientificamerican.com', 'guinnessworldrecords.com', 'si.edu', 'noaa.gov', 'esa.int')
BLOCK = re.compile(r'\b(election|minister|president|political|parliament|party|cricket|football|celebrity|death|died|killed|war|shoot|religio\w*|god|allah|buddha|hindu|muslim|christian|caste|sex\w*|nude|suicide|cure|treatment|diagnos\w*)\b', re.I)
FICTION_FRAME = re.compile(r'^(imagine if|in a world where|what if)\b', re.I)
NAME_RE = re.compile(r'(?<![.!?]\s)(?<!^)\b[A-Z][a-z]{2,}\s+[A-Z][a-z]{2,}\b')


def source_tier(url):
    h = urlparse(url).netloc.lower()
    if any(d in h for d in DENY):
        return 'denied'
    if h.endswith('.gov') or '.gov.' in h or h.endswith('.edu') or any(m in h for m in MAJOR):
        return 'major'
    return 'other'


def true_weird_ok(claim, quote, url, anchor_words):
    """One-source TRUE gate (approved for the weird-true lane only). Returns (ok, reason)."""
    t = source_tier(url)
    if t != 'major':
        return False, 'source not primary/major: ' + t
    if BLOCK.search(claim):
        return False, 'blocked topic'
    low = quote.lower()
    toks = [w for w in anchor_words if len(w) > 3]
    if not toks or not any(w.lower() in low for w in toks):
        return False, 'anchor not in quote'
    cl = re.sub(r'\W+', ' ', claim.lower()).split()
    if len(cl) < 5 or len(cl) > 40:
        return False, 'claim length'
    nums = re.findall(r'\d[\d,.]*', claim)
    for n in nums:
        if n not in quote:
            return False, 'number not in quote: ' + n
    return True, ''


def fiction_ok(text):
    """Mechanical gate for labeled fiction: no digits, frame required, no real-person names, no blocked topics."""
    s = text.strip()
    if not FICTION_FRAME.match(s):
        return False, 'missing fiction frame'
    if re.search(r'\d', s):
        return False, 'contains digit'
    if BLOCK.search(s):
        return False, 'blocked topic'
    if NAME_RE.search(s):
        return False, 'looks like a real name'
    if len(s.split()) < 8 or len(s.split()) > 60:
        return False, 'length'
    return True, ''


def org_name(url):
    h = urlparse(url).netloc.lower().replace('www.', '')
    return h


def caption(card):
    if card['tier'] == 'fiction':
        return 'FICTION: ' + card['text']
    return card['text'] + ' (Source: %s)' % card['source_org']   # no 'fictional dialogue' line on true reels (pk 2026-12-08)


def make_true_card(topic, claim, quote, url, lane):
    return {'id': 'w-' + hashlib.sha1((topic + claim).encode()).hexdigest()[:10], 'tier': 'true_weird', 'lang': 'ne', 'lane': lane,
            'topic': topic, 'text': 'According to %s, %s' % (org_name(url), claim[0].lower() + claim[1:]), 'claim': claim,
            'source_url': url, 'source_org': org_name(url), 'quote': quote, 'verified_on_page': True}


def make_fiction_card(text, topic=''):
    return {'id': 'f-' + hashlib.sha1(text.encode()).hexdigest()[:10], 'tier': 'fiction', 'lang': 'ne', 'topic': topic, 'text': text.strip(), 'label': 'FICTION'}


def not_posted(card, history):
    return card['id'] not in history.get('posted_ids', []) and card.get('topic', '') not in history.get('posted_topics', [])


def list_has_unverified_numbers(text, verified_numbers):
    return any(n not in verified_numbers for n in re.findall(r'\d[\d,.]*', text))
