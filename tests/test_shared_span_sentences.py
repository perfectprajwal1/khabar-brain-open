"""_shared_span_sentences: surfaces sentences whose wording two shown pages share
verbatim (8+ tokens), so the extraction model can pick quotes the write stage's
M01 cross-source gate can confirm. Deterministic; every hint is a real page substring."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import discover_facts as df

SHARED = 'the wood frog floods its cells with glucose to survive being frozen solid'
A = ('Winter is hard for amphibians. The wood frog floods its cells with glucose to survive being frozen solid, scientists report. '
     'A unique sentence about alpha research stations and their winter logistics. ')
B = ('A different opening about cryobiology. Researchers found the wood frog floods its cells with glucose to survive being frozen solid. '
     'Beta-only wording about satellite orbits and drag coefficients over time. ')
C = ('Completely unrelated page about volcanic eruptions on ocean ridges and basalt flows. ') * 4


class SharedSpanSentences(unittest.TestCase):
    def test_shared_sentence_found_for_both_pages(self):
        shown = [('https://a.example/p', A, []), ('https://b.example/p', B, [])]
        out = df._shared_span_sentences(shown)
        self.assertEqual(len(out['https://a.example/p']), 1)
        self.assertEqual(len(out['https://b.example/p']), 1)
        self.assertIn('glucose', out['https://a.example/p'][0])
        self.assertIn('glucose', out['https://b.example/p'][0])

    def test_unshared_sentences_not_listed(self):
        shown = [('https://a.example/p', A, []), ('https://b.example/p', B, [])]
        out = df._shared_span_sentences(shown)
        for u, ss in out.items():
            for s in ss:
                self.assertNotIn('alpha research stations', s)
                self.assertNotIn('satellite orbits', s)

    def test_every_hint_is_verbatim_substring_of_its_page(self):
        shown = [('https://a.example/p', A, []), ('https://b.example/p', B, []), ('https://c.example/p', C, [])]
        out = df._shared_span_sentences(shown)
        for u, t, _ in shown:
            for s in out[u]:
                self.assertIn(s, t)
                self.assertTrue(20 <= len(s) <= 220)
        self.assertEqual(out['https://c.example/p'], [])

    def test_no_shared_wording_means_no_hints(self):
        shown = [('https://a.example/p', 'Alpha wording about frogs in winter ice. ' * 6, []),
                 ('https://b.example/p', 'Beta wording about deserts and summer heat. ' * 6, [])]
        out = df._shared_span_sentences(shown)
        self.assertEqual(out['https://a.example/p'], [])
        self.assertEqual(out['https://b.example/p'], [])


if __name__ == '__main__':
    unittest.main()
