"""Weird-true source: Wikipedia 'Did you know' hooks -> one major-source sentence that backs the hook -> TRUE weird card.
New file, dry run. Hook alone is never enough: a sentence on a major/.gov reference page must share the hook's key words and numbers."""
import sys, re, json, time, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import research_cards as rc
import research_verify as rv
import discover_facts as df
import sourcepack

API = 'https://en.wikipedia.org/w/api.php?action=query&prop=revisions&rvprop=content&rvslots=main&format=json&formatversion=2&titles='
SKIP = re.compile(r'\b(film|album|song|novel|series|episode|footballer|cricketer|politician|actor|actress|singer|band|game|video game|born|elected|party|album|saint|church|temple|bishop|priest)\b', re.I)


def parse_hooks(wikitext):
    out = []
    for l in wikitext.splitlines():
        if not l.startswith('* ... that'):
            continue
        m = re.search(r"'''+\[\[([^\]|#]+)(?:\|[^\]]*)?\]\]'''+", l)
        if not m:
            continue
        txt = re.sub(r"\{\{[^}]*\}\}|''\(pictured\)''|\[\[(?:[^\]|]*\|)?([^\]]*)\]\]|'{2,}", lambda x: x.group(1) or '', l[2:])
        txt = txt.replace('&nbsp;', ' ').replace('... that', 'that').strip()
        out.append({'title': m.group(1).strip(), 'hook': txt})
    return out


def fetch_hooks(month_path='2025/November'):
    d = json.loads(sourcepack.get(API + urllib.parse.quote('Wikipedia:Did_you_know_archive/' + month_path)))
    return parse_hooks(d['query']['pages'][0]['revisions'][0]['slots']['main']['content'])


def hook_ok(h):
    return not SKIP.search(h['hook']) and not rc.BLOCK.search(h['hook']) and len(h['hook'].split()) <= 40


def backing_sentence(hook, ref_text, title):
    hw = df.topic_words(hook) - df.GENERIC
    best = None
    for s in rv.sentences(ref_text):
        if not rv.numbers_match(hook, s):
            continue
        ov = len(hw & (df.topic_words(s) - df.GENERIC))
        if ov >= max(3, (len(hw) + 1) // 2) and rv.anchored(title, s) and (best is None or ov > best[0]):
            best = (ov, s)
    return best[1] if best else None


def card_for(h, lane='weird', fetch=None, extlinks=None, pause=0.4):
    fetch = fetch or df.fetch
    links = (extlinks or (lambda t: [u for u in df.wiki_extlinks(t, domains=None, limit=30) if rc.source_tier(u) == 'major'][:5]))(h['title'])
    for u in links:
        time.sleep(pause)
        try:
            t = fetch(u)
        except Exception as e:
            rv.STATS[rv.classify(e)] += 1
            continue
        s = backing_sentence(h['hook'], t, h['title'])
        if not s:
            rv.STATS['dyk_no_backing_sentence'] += 1
            continue
        ok, why = rc.true_weird_ok(s, s, u, list(rv.subject_words(h['title'])))
        if ok:
            return rc.make_true_card(h['title'], s, s, u, lane) | {'hook': h['hook']}, ''
        rv.STATS['dyk_gate_' + why.split(':')[0].replace(' ', '_')] += 1
    return None, 'no major-source sentence backs the hook'
