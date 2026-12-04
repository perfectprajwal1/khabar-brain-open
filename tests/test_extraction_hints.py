"""_candidate_quotes: verbatim sentence hints for the extraction prompt. Every hint
is a real substring of the page (so copying it can never paraphrase), ranked by
content-word overlap with the claims, inside the 20-220 char quote rules."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import discover_facts as df

PAGE = ('Deep under the ice, something surprising happens. '
        'The wood frog survives being frozen solid by flooding its cells with glucose, a natural antifreeze. '
        'A. '
        'Researchers at several universities study this freeze tolerance each winter in Alaska. '
        'Completely unrelated sentence about orbital mechanics and satellite drag coefficients.')


class CandidateQuotes(unittest.TestCase):
    def test_every_hint_is_verbatim_substring(self):
        hints = df._candidate_quotes(PAGE, ['Wood frogs survive freezing using glucose as antifreeze.'])
        self.assertTrue(hints)
        for h in hints:
            self.assertIn(h, PAGE)
            self.assertTrue(20 <= len(h) <= 220)

    def test_ranked_by_claim_overlap(self):
        hints = df._candidate_quotes(PAGE, ['Wood frogs survive freezing using glucose as antifreeze.'])
        self.assertEqual(hints[0], 'The wood frog survives being frozen solid by flooding its cells with glucose, a natural antifreeze.')

    def test_unrelated_page_gives_few_or_none(self):
        hints = df._candidate_quotes('Orbital mechanics govern satellites. Drag decays orbits over time. ' * 10,
                                     ['Wood frogs survive freezing using glucose.'])
        self.assertEqual(hints, [])

    def test_respects_k_and_dedupes(self):
        page = 'The wood frog freezes solid in winter. ' * 20
        hints = df._candidate_quotes(page, ['wood frog freeze'], k=5)
        self.assertEqual(len(hints), 1)


if __name__ == '__main__':
    unittest.main()
