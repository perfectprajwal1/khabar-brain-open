"""Probe candidate fact sources from a GitHub runner (pk 2026-12-10 lane change via main).

The new lane needs sources that a runner can actually open: plain HTTP, no JavaScript, no
login, no cookie wall. This script fetches each candidate the same way the researcher does
(urllib, browser-ish UA, 25 s timeout, follow redirects) and prints one row per source with
the status, content type, bytes read and the page title or first JSON key, so the decision
rests on a real fetch from CI and not on a laptop.

Read-only. It never writes to the repo and never banks a fact.
"""
import json
import re
import sys
import urllib.error
import urllib.request

UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36 khabar-brain-source-probe'

SOURCES = [
    # discovery + primary text (already in use)
    ('wikipedia-api-category', 'https://en.wikipedia.org/w/api.php?action=query&list=categorymembers&cmtitle=Category:Electricity_pricing&format=json&cmlimit=10'),
    ('wikipedia-api-search', 'https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch=electricity%20tariff%20Nepal&format=json&srlimit=5'),
    ('wikipedia-article', 'https://en.wikipedia.org/wiki/Electricity_pricing'),
    # money
    ('worldbank-api', 'https://api.worldbank.org/v2/country/NPL/indicator/SP.POP.TOTL?format=json&per_page=5'),
    ('nrb-home', 'https://www.nrb.org.np/'),
    ('nrb-macro', 'https://www.nrb.org.np/category/current-macroeconomic-and-financial-situation/'),
    ('nso-home', 'https://nsonepal.gov.np/'),
    ('mof-home', 'https://mof.gov.np/'),
    ('imf-country', 'https://www.imf.org/en/Countries/NPL'),
    # nepal / infrastructure
    ('nea-home', 'https://nea.org.np/'),
    ('nea-tariff', 'https://nea.org.np/tariff'),
    ('dor-home', 'https://www.dor.gov.np/'),
    ('dhm-home', 'https://www.dhm.gov.np/'),
    ('icimod-home', 'https://www.icimod.org/'),
    ('survey-dept', 'https://survey.gov.np/'),
    ('ntb', 'https://ntb.gov.np/'),
    # body
    ('who-factsheets', 'https://www.who.int/news-room/fact-sheets'),
    ('who-detail', 'https://www.who.int/news-room/fact-sheets/detail/hypertension'),
    ('nih-pubmed', 'https://pubmed.ncbi.nlm.nih.gov/?term=remittance+household+health+nepal'),
]


def title_of(ctype, body):
    text = body.decode('utf-8', 'replace')
    if 'json' in (ctype or ''):
        try:
            return json.dumps(json.loads(text))[:120]
        except Exception:
            return text[:120]
    m = re.search(r'<title[^>]*>(.*?)</title>', text, re.I | re.S)
    return re.sub(r'\s+', ' ', m.group(1)).strip()[:120] if m else text[:120].replace('\n', ' ')


def probe(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': '*/*'})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            body = r.read(200000)
            ctype = r.headers.get('content-type')
            return {'status': r.status, 'ctype': (ctype or '').split(';')[0], 'bytes': len(body), 'title': title_of(ctype, body)}
    except urllib.error.HTTPError as e:
        return {'status': e.code, 'error': 'HTTPError %s' % e.code}
    except Exception as e:
        return {'error': '%s: %s' % (type(e).__name__, str(e)[:160])}


def main(out='source_probe.json'):
    rows = []
    for name, url in SOURCES:
        r = probe(url)
        r.update({'name': name, 'url': url})
        rows.append(r)
        print('%-22s %-6s %-26s %8s  %s' % (name, r.get('status', 'ERR'), r.get('ctype', r.get('error', ''))[:26], r.get('bytes', 0), r.get('title', '')[:80]))
    with open(out, 'w', encoding='utf-8') as fh:
        json.dump(rows, fh, ensure_ascii=False, indent=1)
    ok = sum(1 for r in rows if r.get('status') == 200)
    print('probe: %d of %d sources answered 200' % (ok, len(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main(*(sys.argv[1:] or [])))
