"""404-URL fallback: when model-invented source URLs die, discovery substitutes REAL
reference links from the candidate's Wikipedia article (pk 2026-12-04). The preferred
bot-friendly domains are tried first; only if live pages stay under 2 does the fallback
open up to the article's other reference links (minus the blocklist). Gates unchanged."""
import sys, unittest
from unittest import mock
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import discover_facts as df

TEXT = 'word ' * 200
EXTLINKS = {'query': {'pages': {'1': {'extlinks': [
    {'*': 'https://amphibiaweb.org/species/wood-frog'},
    {'*': 'https://www.britannica.com/animal/wood-frog'},
    {'*': 'https://web.archive.org/web/2020/http://dead.example/x'},
    {'*': 'http://insecure.example/no'},
    {'*': 'https://www.livescience.com/wood-frog-freezes'},
]}}}}


def cand():
    return {'id': 'wood-frog-freezing', 'topic': 'Wood frog freezes solid', 'claim': 'The wood frog freezes.',
            'wiki_title': 'Wood frog',
            'sources': [{'org': 'natgeo', 'url': 'https://www.nationalgeographic.com/invented-404'},
                        {'org': 'sciam', 'url': 'https://www.scientificamerican.com/invented-404'}],
            'claims': [{'id': 'c1', 'text': 'It freezes.', 'sources': [
                {'org': 'natgeo', 'url': 'https://www.nationalgeographic.com/invented-404'}]}]}


def fake_fetch(url):
    if 'invented-404' in url:
        raise df.urllib.error.HTTPError(url, 404, 'Not Found', None, None)
    return TEXT


class WikiExtlinks(unittest.TestCase):
    def test_preferred_domains_only_by_default(self):
        with mock.patch.object(df.sourcepack, 'get', return_value=__import__('json').dumps(EXTLINKS)):
            self.assertEqual(df.wiki_extlinks('Wood frog'), ['https://www.livescience.com/wood-frog-freezes'])

    def test_fallback_excludes_blocklist_and_non_https(self):
        with mock.patch.object(df.sourcepack, 'get', return_value=__import__('json').dumps(EXTLINKS)):
            got = df.wiki_extlinks('Wood frog', domains=None, limit=8)
        self.assertIn('https://amphibiaweb.org/species/wood-frog', got)
        self.assertIn('https://www.livescience.com/wood-frog-freezes', got)
        self.assertNotIn('https://www.britannica.com/animal/wood-frog', got)
        self.assertNotIn('https://web.archive.org/web/2020/http://dead.example/x', got)
        self.assertEqual(len([u for u in got if u.startswith('http://')]), 0)


class EnrichFallback(unittest.TestCase):
    def test_dead_model_urls_replaced_by_real_links(self):
        c = cand()
        pages = {}
        for s in c['sources']:
            try:
                pages[s['url']] = {'status': 'ok', 'text': df.fetch(s['url'])}
            except Exception as e:
                pages[s['url']] = {'status': type(e).__name__, 'text': ''}
        with mock.patch.object(df.sourcepack, 'get', return_value=__import__('json').dumps(EXTLINKS)), \
             mock.patch.object(df, 'fetch', side_effect=fake_fetch):
            df.enrich_from_wiki(c, pages, 'Wood frog')
            ok = sum(1 for p in pages.values() if p['status'] == 'ok' and len(p['text']) > 400)
            if ok < 2:
                df.enrich_from_wiki(c, pages, 'Wood frog', domains=None, limit=8)
        urls = {s['url'] for s in c['sources']}
        self.assertIn('https://www.livescience.com/wood-frog-freezes', urls)       # preferred pass
        self.assertIn('https://amphibiaweb.org/species/wood-frog', urls)           # fallback pass
        claim_urls = {s['url'] for s in c['claims'][0]['sources']}
        self.assertIn('https://amphibiaweb.org/species/wood-frog', claim_urls)     # claims enriched too
        ok = sum(1 for p in pages.values() if p['status'] == 'ok' and len(p['text']) > 400)
        self.assertGreaterEqual(ok, 2)                                             # extraction would proceed


if __name__ == '__main__':
    unittest.main()
