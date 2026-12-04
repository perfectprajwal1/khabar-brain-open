"""google_trends + discovery seeding: the proposal prompt carries today's trending
searches as inspiration ONLY when the RSS answers; a dead feed changes nothing."""
import sys, types, unittest
from unittest import mock
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import google_trends
import discover_facts

RSS = b'''<?xml version="1.0"?><rss version="2.0"><channel><title>Daily Search Trends</title>
<item><title>Volcano eruption Iceland</title></item>
<item><title>tottenham vs fulham</title></item>
<item><title>volcano eruption iceland</title></item>
</channel></rss>'''


class FakeResp:
    def __init__(self, data):
        self.data = data
    def read(self):
        return self.data
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False


class FetchTrending(unittest.TestCase):
    def test_parses_and_dedupes_case_insensitive(self):
        with mock.patch.object(google_trends.urllib.request, 'urlopen', return_value=FakeResp(RSS)):
            self.assertEqual(google_trends.fetch_trending(geos=('NP',)), ['Volcano eruption Iceland', 'tottenham vs fulham'])

    def test_failure_returns_empty(self):
        with mock.patch.object(google_trends.urllib.request, 'urlopen', side_effect=OSError('down')):
            self.assertEqual(google_trends.fetch_trending(), [])


class PromptSeeding(unittest.TestCase):
    def _captured_prompt(self, trends):
        fake_llm = types.SimpleNamespace(run=lambda *a, **k: ({'candidates': []}, {'provider': 'fake'}))
        with mock.patch.object(discover_facts.google_trends, 'fetch_trending', return_value=trends):
            with mock.patch.dict(sys.modules, {'llm': fake_llm}):
                try:
                    discover_facts.discover('/tmp/trends-test-out', maxn=2, apply=False)
                except SystemExit:
                    pass
        return fake_llm

    def test_trends_seeded_into_prompt(self):
        seen = {}
        def run(*a, **k):
            seen['prompt'] = a[1]
            return {'candidates': []}, {'provider': 'fake'}
        fake_llm = types.SimpleNamespace(run=run)
        with mock.patch.object(discover_facts.google_trends, 'fetch_trending',
                               return_value=['Volcano eruption Iceland', 'tottenham vs fulham']):
            with mock.patch.dict(sys.modules, {'llm': fake_llm}):
                try:
                    discover_facts.discover('/tmp/trends-test-out', maxn=2, apply=False)
                except SystemExit:
                    pass
        self.assertIn('Volcano eruption Iceland', seen['prompt'])
        self.assertIn('ONLY if', seen['prompt'])
        self.assertLess(seen['prompt'].index('Trending searches'), seen['prompt'].index('Reply ONLY JSON'))

    def test_no_trends_prompt_unchanged(self):
        seen = {}
        def run(*a, **k):
            seen['prompt'] = a[1]
            return {'candidates': []}, {'provider': 'fake'}
        fake_llm = types.SimpleNamespace(run=run)
        with mock.patch.object(discover_facts.google_trends, 'fetch_trending', return_value=[]):
            with mock.patch.dict(sys.modules, {'llm': fake_llm}):
                try:
                    discover_facts.discover('/tmp/trends-test-out', maxn=2, apply=False)
                except SystemExit:
                    pass
        self.assertNotIn('Trending searches', seen['prompt'])


if __name__ == '__main__':
    unittest.main()
