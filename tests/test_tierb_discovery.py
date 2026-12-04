"""pk 2026-12-04 'go all' (picks 1-4 via main): Tier-B-first official discovery, wide sweep,
bank floor 30, source-type anchor. These tests pin the APPROVED Tier B rule (one official
whitelisted page may carry a claim alone, spoken with attribution) through discovery and the
write gate, plus GLM's stricter wire-credit syndication check. No gate is loosened:
non-official claims still need 2 independent sources, verbatim, numbers and scope unchanged."""
import sys, unittest, copy
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
import fact_rules
from fact_rules import check_fact
import write_gate
import discover_facts

PAD = ' filler words about the agency and its mission.' * 40
Q = 'The agency says the glacier retreated steadily over the past century.'
WHO_URL = 'https://www.who.int/news-room/fact-sheets/detail/example'
GOV_URL = 'https://www.example-agency.gov/facts/example'
BLOG_URL = 'https://random-blog.example.com/post/1'


def _single(url, org, q=Q, claim='The glacier retreated steadily over the past century.'):
    return {'topic': 'glacier retreat', 'claim': claim,
            'sources': [{'org': org, 'url': url, 'quotes': [q]}]}


def _pages(url, text):
    return {url: {'status': 'ok', 'text': text + PAD}}


class TierBOfficialSingleSource(unittest.TestCase):
    def test_who_int_alone_passes_check_fact(self):
        E, W = check_fact(_single(WHO_URL, 'WHO'), _pages(WHO_URL, Q))
        self.assertEqual(E, [])

    def test_gov_alone_passes_check_fact(self):
        E, W = check_fact(_single(GOV_URL, 'Agency'), _pages(GOV_URL, Q))
        self.assertEqual(E, [])

    def test_non_official_single_still_needs_strong_source(self):
        E, W = check_fact(_single(BLOG_URL, 'Blog'), _pages(BLOG_URL, Q))
        self.assertTrue(any('approved strong source' in e for e in E))

    def test_official_quote_still_must_be_verbatim(self):
        E, W = check_fact(_single(WHO_URL, 'WHO', q='Words never printed on the page at all here.'),
                          _pages(WHO_URL, Q))
        self.assertTrue(any('not found verbatim' in e for e in E))

    def test_write_gate_admits_single_official(self):
        self.assertIsNone(write_gate.fact_writable(_single(WHO_URL, 'WHO'), _pages(WHO_URL, Q)))

    def test_write_gate_still_requires_two_for_non_official(self):
        self.assertIsNotNone(write_gate.fact_writable(_single(BLOG_URL, 'Blog'), _pages(BLOG_URL, Q)))

    def test_shape_allows_single_official_urls(self):
        cand = {'id': 'glacier-retreat', 'topic': 'glacier retreat story', 'claim': 'The glacier retreated steadily.',
                'sources': [{'org': 'WHO', 'url': WHO_URL}],
                'claims': [{'id': 'c1', 'text': 'The glacier retreated steadily.', 'sources': [{'org': 'WHO', 'url': WHO_URL}]}]}
        self.assertEqual(discover_facts.shape_problems(cand, set(), []), [])

    def test_shape_still_rejects_single_non_official(self):
        cand = {'id': 'glacier-retreat', 'topic': 'glacier retreat story', 'claim': 'The glacier retreated steadily.',
                'sources': [{'org': 'Blog', 'url': BLOG_URL}],
                'claims': [{'id': 'c1', 'text': 'The glacier retreated steadily.', 'sources': [{'org': 'Blog', 'url': BLOG_URL}]}]}
        P = discover_facts.shape_problems(cand, set(), [])
        self.assertTrue(any('fewer than 2 source URLs' in p for p in P))


class WireCreditSyndication(unittest.TestCase):
    """GLM via pk 2026-12-04: two outlets can both descend from one wire story; a shared
    byline/credit near the top of both pages counts them as one source."""

    def _two(self, texta, textb):
        qa = 'The comet last visited the inner solar system long ago.'
        qb = 'Astronomers tracked the comet across the night sky.'
        f = {'topic': 'comet visit', 'claim': 'A comet visited the inner solar system.',
             'sources': [{'org': 'OutletA', 'url': 'https://outlet-a.example.com/1', 'quotes': [qa]},
                         {'org': 'OutletB', 'url': 'https://outlet-b.example.com/2', 'quotes': [qb]}]}
        p = {'https://outlet-a.example.com/1': {'status': 'ok', 'text': texta.replace('QQQ', qa) + PAD},
             'https://outlet-b.example.com/2': {'status': 'ok', 'text': textb.replace('QQQ', qb) + PAD}}
        return f, p

    def test_shared_wire_credit_counts_as_one_source(self):
        f, p = self._two('Reuters reporting: QQQ', 'By Reuters staff. QQQ')
        E, W = check_fact(f, p)
        self.assertTrue(any('same wire story' in e for e in E))

    def test_wire_on_one_page_only_is_fine(self):
        f, p = self._two('Reuters reporting: QQQ', 'QQQ')
        E, W = check_fact(f, p)
        self.assertFalse(any('same wire story' in e for e in E))

    def test_wire_buried_past_the_byline_zone_is_ignored(self):
        f, p = self._two('QQQ', 'QQQ' + ' more words.' * 400 + ' reuters')
        E, W = check_fact(f, p)
        self.assertFalse(any('same wire story' in e for e in E))


class BankFloor(unittest.TestCase):
    def test_reserve_floor_is_30(self):
        import inspect, build_reserve
        sig = inspect.signature(build_reserve.refill)
        self.assertEqual(sig.parameters['target'].default, 30)

    def test_expired_entries_purged(self):
        import build_reserve, datetime
        today = datetime.date(2026, 12, 4)
        self.assertTrue(build_reserve._expired({'expires': '2026-12-03'}, today))
        self.assertFalse(build_reserve._expired({'expires': '2026-12-04'}, today))
        self.assertFalse(build_reserve._expired({}, today))


if __name__ == '__main__':
    unittest.main()
