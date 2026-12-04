"""writable_problems mirrors the write stage's admission rule (pk 2026-12-04 'Fix km
brain'): 2 independent sources each carrying their own verbatim quote, no shared
wording required. write_gate.fact_writable is the single shared definition, so these
tests exercise the same code brain.py calls before any model request."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
import discover_facts as df
import write_gate

QA = 'The wood frog floods its cells with glucose to survive being frozen solid in winter.'
QB = 'During the freeze the frog breathing, blood flow, and heart beat cease completely.'
A = ('Intro words about amphibians. %s Researchers return each winter to study this.' % QA) * 6
B = ('A different opening about cryobiology. %s The finding was confirmed in the field.' % QB) * 6

URLA, URLB = 'https://en.wikipedia.org/w/api.php?titles=Wood_frog', 'https://animaldiversity.org/accounts/Lithobates_sylvaticus/'


def _cand(qa=QA, qb=QB, urlb=URLB):
    return {'id': 'wood-frog-freeze', 'topic': 'wood frog freeze', 'claim': 'Wood frogs survive freezing solid.',
            'sources': [{'org': 'Wikipedia', 'url': URLA, 'quotes': [qa]},
                        {'org': 'Animal Diversity Web', 'url': urlb, 'quotes': [qb]}],
            'claims': [{'id': 'c1', 'text': 'Wood frogs survive freezing solid.',
                        'sources': [{'org': 'Wikipedia', 'url': URLA, 'quotes': [qa]},
                                    {'org': 'Animal Diversity Web', 'url': urlb, 'quotes': [qb]}]}]}


def _pages(ta=A, tb=B):
    return {URLA: {'status': 'ok', 'text': ta}, URLB: {'status': 'ok', 'text': tb}}


class WritableNewRule(unittest.TestCase):
    def test_two_independent_quoted_sources_writable(self):
        # no shared wording between A and B beyond the frog story - and that is now fine
        self.assertEqual(df.writable_problems(_cand(), _pages()), [])

    def test_same_owner_group_rejects(self):
        # two wikipedia.org URLs: one owner group, not independent
        cand = _cand(urlb='https://en.wikipedia.org/w/api.php?titles=Lithobates_sylvaticus')
        P = df.writable_problems(cand, _pages())
        self.assertTrue(P and 'independent' in P[0])

    def test_non_verbatim_quote_rejects(self):
        cand = _cand(qb='This exact sentence does not appear on page B at all.')
        P = df.writable_problems(cand, _pages())
        self.assertTrue(P)

    def test_one_quoted_source_rejects(self):
        cand = _cand()
        cand['sources'] = cand['sources'][:1]
        cand['claims'][0]['sources'] = cand['claims'][0]['sources'][:1]
        P = df.writable_problems(cand, _pages())
        self.assertTrue(P)

    def test_fewer_than_two_pages_rejects(self):
        P = df.writable_problems(_cand(), {URLA: {'status': 'ok', 'text': A}})
        self.assertTrue(P)


if __name__ == '__main__':
    unittest.main()
