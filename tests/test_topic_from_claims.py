"""Claim-derived reel topic (pk 2026-12-05 'yes 1', GLM option 1).

The discovered-path topic is derived from the ledger's verified claim sentences,
limited to the composer's spoken subset (hook by _score + first 5 others), and
must share a content word with the discovery string (anti-onion)."""
import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import fact_composer, topic_from_claims


def claim(cid, text):
    return {'id': cid, 'text': text, 'sources': []}


EARTH_CLAIMS = [
    claim('c1', "Because the inner core is not rigidly connected to the Earth's solid mantle, the possibility that it rotates slightly more quickly or slowly than the rest of Earth has long been considered."),
    claim('c2', 'Instead, scientists map the interior by watching how seismic waves from earthquakes are bent, reflected, sped up, or delayed by the various layers.'),
]


class SpokenSubsetTests(unittest.TestCase):
    def test_matches_composer_hook_plus_first_five(self):
        claims = [claim('c%d' % i, 'claim text number %d with a figure %d' % (i, 100 + i)) for i in range(1, 9)]
        subset = topic_from_claims.spoken_subset(claims)
        # composer: hook = max by _score (all tie here: each has a headline number -> first
        # in ledger order wins), then the first 5 others in ledger order.
        hook = max(claims, key=fact_composer._score)
        expected = [hook] + [c for c in claims if c['id'] != hook['id']][:5]
        self.assertEqual([c['id'] for c in subset], [c['id'] for c in expected])
        self.assertEqual(len(subset), 6)

    def test_short_ledger_spoken_in_full(self):
        self.assertEqual(len(topic_from_claims.spoken_subset(EARTH_CLAIMS)), 2)
        self.assertEqual(topic_from_claims.spoken_subset([]), [])


class DeriveTopicTests(unittest.TestCase):
    def test_picks_highest_overlap_claim_words_only(self):
        t = topic_from_claims.derive_topic('Earth inner core rotates independently', EARTH_CLAIMS)
        self.assertIsNotNone(t)
        # every word of the label comes from a verified claim sentence, nothing invented
        self.assertTrue(any(t in c['text'] for c in EARTH_CLAIMS), t)
        # c1 carries the discovery words (inner, core, rotates, earth), c2 does not
        self.assertIn('inner core', t)

    def test_zero_overlap_returns_none(self):
        # The onion case at discovery level: verified claims are about something else.
        t = topic_from_claims.derive_topic('Why bananas ripen overnight', EARTH_CLAIMS)
        self.assertIsNone(t)

    def test_long_label_clipped_at_clause_boundary(self):
        long_claim = [claim('c1', 'Venus has a strange kind of metal snow on its peaks, and this shiny coating glints in the radar images from orbiters.')]
        t = topic_from_claims.derive_topic('Metal snow on Venus', long_claim, max_words=12)
        self.assertIsNotNone(t)
        self.assertLessEqual(len(t.split()), 12)
        self.assertNotIn('and this', t)

    def test_no_claims_returns_none(self):
        self.assertIsNone(topic_from_claims.derive_topic('anything', []))

    def test_clip_never_dangles_a_parenthesis_or_connector(self):
        # Live 2026-12-05 mimic proof: the 12-word clip ended '...holds its arms out' inside an
        # open parenthesis; diatom's ended on the connector 'in'. Both must be trimmed clean.
        claims = [claim('c1', 'Among the animals mimicked are lionfish (the octopus holds its arms out radially to mimic the spines)')]
        t = topic_from_claims.derive_topic('Mimic octopus impersonates other sea creatures', claims)
        self.assertEqual(t, 'Among the animals mimicked are lionfish')
        claims2 = [claim('c1', 'The silica deposition that takes place from the membrane bound vesicle in diatoms has been hypothesized to be a result of silaffins.')]
        t2 = topic_from_claims.derive_topic('Diatoms build glass shells from dissolved silica', claims2)
        self.assertNotRegex(t2, r'\b(in|of|from|to|and|or)$')


class AdmissionIntegrationTests(unittest.TestCase):
    def test_onion_fact_rejected_at_admission(self):
        # write_stage_errors end to end: a fact whose real, verified claims do not match
        # its discovery topic is refused before banking (jupiter fixture claims, alien topic).
        import json, build_reserve
        FIX = json.loads((ROOT / 'tests' / 'fixtures_reserve_write_checks.json').read_text())
        PAD = ('Science reporting collected for verification. This paragraph holds source text '
               'quoted verbatim for the claim checks and is long enough to count as a fetched page. ')
        def fake_pages(fact):
            return {u: {'status': 'ok', 'text': PAD + ' '.join(qs) + ' ' + PAD}
                    for u, qs in FIX['jupiter_pages'].items()}
        onion = dict(FIX['jupiter_fact'], topic='Bananas ripen overnight on the moon')
        errs = build_reserve.write_stage_errors(onion, fake_pages)
        self.assertTrue(any('share no content word' in e for e in errs), errs)

    def test_real_bank_facts_still_admit(self):
        # earth (post-dedupe) and jupiter derive quote-supported topics that match discovery.
        import json, build_reserve
        FIX = json.loads((ROOT / 'tests' / 'fixtures_reserve_write_checks.json').read_text())
        PAD = ('Science reporting collected for verification. This paragraph holds source text '
               'quoted verbatim for the claim checks and is long enough to count as a fetched page. ')
        def fake_pages(key):
            def fetch_pages(fact):
                return {u: {'status': 'ok', 'text': PAD + ' '.join(qs) + ' ' + PAD}
                        for u, qs in FIX[key].items()}
            return fetch_pages
        self.assertEqual(build_reserve.write_stage_errors(FIX['earth_fact'], fake_pages('earth_pages')), [])
        self.assertEqual(build_reserve.write_stage_errors(FIX['jupiter_fact'], fake_pages('jupiter_pages')), [])


if __name__ == '__main__':
    unittest.main()
