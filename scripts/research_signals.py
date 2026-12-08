"""Daily researcher, step 1+2: page-first candidate titles (no model, no guessed URLs).

Titles come from Wikipedia category members (real pages by construction), ranked by real
Wikipedia pageviews (free, keyless) as a curiosity signal. Lane weights come from
assets/research/lanes.json and, when present, niche_pick.json from niche_watch.py.
Signals only choose WHAT to research first. They never touch a fact gate.
"""
import json, random, time, urllib.parse, datetime
from pathlib import Path
import sourcepack

ROOT = Path(__file__).resolve().parent.parent
LANES = ROOT / 'assets' / 'research' / 'lanes.json'
API = 'https://en.wikipedia.org/w/api.php'
PAUSE = 0.4   # polite pacing: Wikimedia rate-limits bursts


def _json(url):
    time.sleep(PAUSE)
    return json.loads(sourcepack.get(url))


def category_titles(cat, depth=1, limit=200, _seen=None):
    """Page titles in Category:cat, plus one level of subcategories."""
    seen = _seen if _seen is not None else set()
    q = (API + '?action=query&list=categorymembers&cmtype=page|subcat&cmlimit=200&format=json&cmtitle='
         + urllib.parse.quote('Category:' + cat.replace(' ', '_')))
    try:
        members = _json(q).get('query', {}).get('categorymembers', [])
    except Exception:
        return []
    out = []
    for m in members:
        t = m.get('title', '')
        if t.startswith('Category:'):
            if depth > 0 and t not in seen and len(seen) < 8:
                seen.add(t)
                out += category_titles(t[len('Category:'):], depth - 1, limit, seen)
        elif ':' not in t and not t.startswith('List of'):
            out.append(t)
    return list(dict.fromkeys(out))[:limit]


def pageviews(title, days=30, today=None):
    """Total en.wikipedia views over the last `days` days; 0 when unknown."""
    today = today or datetime.datetime.utcnow().date()
    end = today - datetime.timedelta(days=1)
    start = end - datetime.timedelta(days=days)
    url = ('https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/'
           + urllib.parse.quote(title.replace(' ', '_'), safe='') + '/daily/' + start.strftime('%Y%m%d') + '/' + end.strftime('%Y%m%d'))
    try:
        return sum(i.get('views', 0) for i in _json(url).get('items', []))
    except Exception:
        return 0


def lane_weights(niche_pick=None):
    lanes = json.loads(LANES.read_text())['lanes']
    w = {k: float(v.get('weight', 0)) for k, v in lanes.items()}
    if niche_pick:
        for l in niche_pick.get('lanes', []):
            if l.get('name') in w and l.get('weight') is not None:
                w[l['name']] = float(l['weight'])
    tot = sum(w.values()) or 1.0
    return {k: v / tot for k, v in w.items()}, lanes


def pick_titles(n=40, niche_pick=None, known_topics=(), rng=None, rank=True, per_lane_pool=12):
    """Return [{'title','lane','views'}] spread over lanes by weight, most-viewed first within a lane."""
    rng = rng or random.Random()
    weights, lanes = lane_weights(niche_pick)
    picked = []
    for lane, w in weights.items():
        quota = max(1, round(n * w))
        pool = []
        for cat in lanes[lane]['categories']:
            pool += category_titles(cat)
        pool = [t for t in dict.fromkeys(pool) if t.lower() not in {k.lower() for k in known_topics}]
        rng.shuffle(pool)
        pool = pool[:max(quota, per_lane_pool)]
        scored = [{'title': t, 'lane': lane, 'views': pageviews(t) if rank else 0} for t in pool]
        scored.sort(key=lambda x: -x['views'])
        picked += scored[:quota]
    return picked
