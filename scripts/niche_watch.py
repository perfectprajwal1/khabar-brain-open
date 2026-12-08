"""Niche layer (YouTube only; TikTok has no free data). Read-only public YouTube Data API.
Quota use: ~LANES*1 search.list calls + a few videos/channels reads (well under the free caps).
Output niche_pick.json: per-lane share of Shorts (<=60 s) over 10K views in the window, small-channel winners,
views per subscriber. LOGGING ONLY (GLM review 2026-12-08, pk): nothing reads this file, zero influence on lanes or facts until ~30 own reels exist.
Key comes from env YT_API_KEY (never printed). Usage: python scripts/niche_watch.py --out niche_pick.json [--max-searches 20]
"""
import os, sys, re, json, datetime, urllib.request, urllib.parse
from pathlib import Path

QUERIES = {
    'animal': 'amazing animal facts shorts',
    'earth': 'earth science volcano earthquake facts shorts',
    'space': 'space planet facts shorts',
    'plant': 'plant nature facts shorts',
    'asia': 'himalaya nepal facts shorts',
}
EXTRA = {'nepali facts': 'अचम्मको तथ्य shorts', 'nepal facts': 'नेपाल रोचक तथ्य shorts', 'psychology facts': 'psychology facts shorts', 'history facts': 'history facts shorts'}   # reference lanes, not researched


def _get(path, params, key):
    params = dict(params, key=key)
    url = 'https://www.googleapis.com/youtube/v3/' + path + '?' + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read().decode())


def dur_seconds(iso):
    m = re.fullmatch(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', iso or '')
    if not m:
        return 10 ** 6
    h, mi, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + s


def score_lane(videos, subs, thresh=10000):
    """videos: [{'views','secs','channel'}]; subs: {channel: count}. Pure function (unit-tested)."""
    v = [x for x in videos if x['secs'] <= 60]
    if not v:
        return {'n': 0, 'share_10k': 0.0, 'small_channel_winners': 0, 'median_vps': 0.0}
    win = [x for x in v if x['views'] >= thresh]
    small = [x for x in win if subs.get(x['channel'], 10 ** 9) < 50000]
    vps = sorted(x['views'] / max(subs.get(x['channel'], 1), 1) for x in v)
    return {'n': len(v), 'share_10k': round(len(win) / len(v), 3), 'small_channel_winners': len(small),
            'median_vps': round(vps[len(vps) // 2], 2)}


def weights_from(lane_scores, base, min_winners=5, cap=0.10, holdout='animal'):
    """Gentle reweight: a lane moves only with >= min_winners small-channel winners, each lane changes by at
    most `cap` of total weight, the holdout lane is never reweighted. Returns {lane: weight} summing to 1."""
    w = dict(base)
    for lane, s in lane_scores.items():
        if lane == holdout or lane not in w or s['small_channel_winners'] < min_winners:
            continue
        w[lane] = w[lane] + max(-cap, min(cap, (s['share_10k'] - 0.3) * 0.5))
    w = {k: max(v, 0.02) for k, v in w.items()}
    tot = sum(w.values())
    return {k: round(v / tot, 3) for k, v in w.items()}


def main(out, max_searches=7, days=14):
    key = os.environ.get('YT_API_KEY', '')
    if not key:
        print('niche_watch: YT_API_KEY not set, skipping (no niche_pick.json written)'); return None
    after = (datetime.datetime.utcnow() - datetime.timedelta(days=days)).strftime('%Y-%m-%dT00:00:00Z')
    base = {k: v['weight'] for k, v in json.loads((Path(__file__).resolve().parent.parent / 'assets/research/lanes.json').read_text())['lanes'].items()}
    lanes_out, calls, exemplars = [], 0, []
    scores = {}
    for lane, q in list(QUERIES.items()) + list(EXTRA.items()):
        if calls >= max_searches:
            break
        try:
            s = _get('search', {'part': 'snippet', 'q': q, 'type': 'video', 'order': 'viewCount', 'publishedAfter': after, 'maxResults': 50, 'videoDuration': 'short'}, key); calls += 1
            ids = [i['id']['videoId'] for i in s.get('items', [])]
            vd = _get('videos', {'part': 'contentDetails,statistics,snippet', 'id': ','.join(ids)}, key)['items'] if ids else []
            chans = list({i['snippet']['channelId'] for i in vd})
            cd = _get('channels', {'part': 'statistics', 'id': ','.join(chans)}, key)['items'] if chans else []
            subs = {c['id']: int(c['statistics'].get('subscriberCount', 0) or 0) for c in cd}
            vids = [{'views': int(i['statistics'].get('viewCount', 0) or 0), 'secs': dur_seconds(i['contentDetails']['duration']),
                     'channel': i['snippet']['channelId'], 'id': i['id'], 'title_len': len(i['snippet']['title'])} for i in vd]
            scores[lane] = score_lane(vids, subs)
            for x in sorted([v for v in vids if v['secs'] <= 60], key=lambda v: -v['views'])[:2]:
                exemplars.append({'lane': lane, 'video_id': x['id'], 'views': x['views'], 'secs': x['secs'], 'title_len': x['title_len']})
        except Exception as e:
            scores[lane] = {'error': type(e).__name__}
    ok = {k: v for k, v in scores.items() if 'error' not in v}
    pick = {'date': datetime.date.today().isoformat(), 'window_days': days, 'searches_used': calls,
            'lanes': [dict(name=k, **v) for k, v in scores.items()], 'exemplars': exemplars,
            'caveat': 'logging only, zero weight influence; YouTube search sample only; TikTok not observable; fact gates unaffected'}
    Path(out).write_text(json.dumps(pick, indent=1)); print('niche_watch: wrote %s (%d searches)' % (out, calls))
    return pick


if __name__ == '__main__':
    a = sys.argv
    g = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    main(g('--out', 'niche_pick.json'), int(g('--max-searches', 7)))
