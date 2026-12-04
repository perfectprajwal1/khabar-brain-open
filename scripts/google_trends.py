"""Google Trends daily trending searches as topic INSPIRATION for discovery
(pk 2026-12-04 "Can't it post from Google trend").

Free public RSS, no key, no cards: https://trends.google.com/trending/rss?geo=XX
(the older /trends/trendingsearches/daily/rss path 404s since 2025). Nepal first,
US as the global fallback. Trends only SEED the proposal prompt; every candidate
still goes through the unchanged evidence gates, banned-word shape rejects and the
writable check, so a sports/celebrity trend can never become a story by itself.
Any fetch/parse failure returns an empty list and discovery runs exactly as before.
"""
import urllib.request
import xml.etree.ElementTree as ET

RSS = 'https://trends.google.com/trending/rss?geo=%s'


def fetch_trending(geos=('NP', 'US'), limit=20, timeout=20):
    """Ordered unique trending titles, Nepal first. [] on any failure."""
    seen, out = set(), []
    for geo in geos:
        try:
            req = urllib.request.Request(RSS % geo, headers={'User-Agent': 'Mozilla/5.0'})
            root = ET.fromstring(urllib.request.urlopen(req, timeout=timeout).read())
            for item in root.iter('item'):
                t = (item.findtext('title') or '').strip()
                if t and t.lower() not in seen:
                    seen.add(t.lower())
                    out.append(t)
        except Exception:
            continue
    return out[:limit]


if __name__ == '__main__':
    for t in fetch_trending():
        print(t)
