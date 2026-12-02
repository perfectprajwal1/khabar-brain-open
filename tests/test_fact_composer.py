import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
from fact_composer import _short

class ShortHookTests(unittest.TestCase):
    def test_never_cuts_inside_a_parenthesis(self):
        # Real tsunami quote 2026-12-01: the 11-word slice ended "(like normal." - garbled hook text.
        q = ('most tsunamis do not result in giant breaking waves (like normal surf waves at the beach '
             'that curl over as they approach shore). Rather, they come in much like very strong and fast moving tides.')
        out = _short(q)
        self.assertEqual(out, 'most tsunamis do not result in giant breaking waves')
        self.assertEqual(out.count('('), out.count(')'))
    def test_balanced_text_unchanged(self):
        self.assertEqual(_short('About 1,350 potentially active volcanoes worldwide.'),
                         'About 1,350 potentially active volcanoes worldwide')
    def test_comma_clause_inside_parens_not_cut_mid_pair(self):
        out = _short('Some deep sea creatures, including the ones anglers fear most (like eels, and others), glow in the dark waters below')
        self.assertEqual(out.count('('), out.count(')'))

if __name__ == '__main__':
    unittest.main()

class DanglingHookTests(unittest.TestCase):
    def test_never_ends_on_dangling_connector_or_participle(self):
        # Real kumari hook 2026-12-02: the 11-word slice ended "...and is said to." on the live reel.
        q = 'Kumari, the living goddess, represents Taleju Bhawani and is said to be the living incarnation of the goddess herself.'
        out = _short(q)
        self.assertEqual(out, 'Kumari, the living goddess, represents Taleju Bhawani')
        self.assertNotIn(out.lower().split()[-1], ('to', 'and', 'is', 'said', 'the', 'of', 'a'))
    def test_undangle_never_empties_the_slice(self):
        from fact_composer import _undangle
        self.assertEqual(_undangle(['the', 'and', 'to']), [])
