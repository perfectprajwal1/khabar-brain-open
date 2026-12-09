import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
from fact_composer import _short, _rehook_pos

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


def _body(text, role='body'):
    return {'n': 0, 'text': text, 'claims': [], 'emotion': 'curious', 'role': role}


class RehookPlacementTests(unittest.TestCase):
    def test_never_lands_mid_sentence(self):
        # live diatom script 2026-12-05 (top 47527220822): the rehook cut 'takes place / from
        # the membrane bound vesicle' in half. It must move to a clean sentence boundary.
        ls = [_body('What is silica uptake and deposition for?', 'hook'),
              _body('Much of the sequencing of diatom genes comes from the search for the mechanism'),
              _body('of silica uptake and deposition in nano-scale patterns in the frustule.'),
              _body('The silica deposition that takes place'),
              _body('from the membrane bound vesicle in diatoms has been hypothesized'),
              _body('to be a result of the activity of silaffins and long chain polyamines.'),
              _body('Diatoms, and their shells (frustules) as diatomite or diatomaceous earth'),
              _body('are important industrial resources used for fine polishing and liquid filtration.')]
        pos = _rehook_pos(ls, len(ls) + 1)
        assert ls[pos - 1]['text'].endswith('.') or ls[pos]['text'][:1].isupper(), pos
        # and it stays inside the 30-70% band on the final line count
        assert 0.30 <= pos / (len(ls) + 1 - 1) <= 0.70

    def test_mid_sentence_gap_is_not_chosen(self):
        ls = [_body('Hook here?', 'hook'),
              _body('A complete sentence.'),
              _body('Another complete one.'),
              _body('The silica deposition that takes place'),
              _body('from the membrane bound vesicle continues'),
              _body('and ends here.'),
              _body('Closing line starts clean')]
        pos = _rehook_pos(ls, len(ls) + 1)
        assert pos != 4, pos   # the mid-sentence gap from the live bug

    def test_middle_fallback_when_no_clean_gap(self):
        ls = [_body('Hook?', 'hook')] + [_body('fragment %d continues' % i) for i in range(5)]
        pos = _rehook_pos(ls, len(ls) + 1)
        assert pos == [i for i, l in enumerate(ls) if l['role'] == 'body'][2]

class ConvoScoreTests(unittest.TestCase):
    def test_punchy_clauses_beat_embedded_prose(self):
        from fact_composer import _convo_score
        punchy = 'They glow in the dark, and the light scares predators away.'
        stiff = 'The bioluminescence exhibited by these organisms has been hypothesized to function as a predator-deterrence mechanism.'
        self.assertGreater(_convo_score(punchy), _convo_score(stiff))
    def test_direct_address_and_questions_score_higher(self):
        from fact_composer import _convo_score
        self.assertGreater(_convo_score('Did you know some octopuses vanish in a blink?'),
                           _convo_score('Some octopuses are able to change their appearance rapidly.'))
    def test_parenthetical_penalized(self):
        from fact_composer import _convo_score
        self.assertLess(_convo_score('Diatoms, and their shells (frustules) as diatomite, are used for polishing.'),
                        _convo_score('Diatoms, and their shells as diatomite, are used for polishing.'))

class LineMixTests(unittest.TestCase):
    def test_split_line_never_cuts_inside_a_sentence(self):
        # pk 2026-12-09 via main (readability gate): a sentence is never cut at a clause or
        # preposition boundary - run 48266617582 shipped 'Turns out, The tidal heating produced'
        # / 'by Io's forced orbital eccentricity ...' and it read as broken speech.
        from fact_composer import _split_line
        line = 'The silica deposition that takes place from the membrane bound vesicle in diatoms has been hypothesized'
        self.assertEqual(_split_line(line, target=7, max_frag=2), [line])

    def test_split_line_splits_whole_sentences_only(self):
        from fact_composer import _split_line
        line = 'Io has hundreds of volcanoes. Some erupt lava dozens of miles high.'
        frags = _split_line(line, target=7, max_frag=3)
        self.assertEqual(frags, ['Io has hundreds of volcanoes.', 'Some erupt lava dozens of miles high.'])
        self.assertEqual(' '.join(frags), line)  # words never changed

    def test_concrete_claims_rank_higher(self):
        from fact_composer import _convo_score
        self.assertGreater(_convo_score('The quake released energy equal to 1,350 bombs.'),
                           _convo_score('The event released a very large amount of energy.'))
