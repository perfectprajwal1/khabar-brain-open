"""pk 2026-12-04 approved changing ONLY the write-stage pre-model skip: a fact is
accepted when 2 independent sources each carry their own verbatim quote. Every other
gate must still fire exactly as before. These tests prove each one does:
verbatim, quote length, numbers, quantifiers/scope, owner-group diversity,
near-identical wording, banned words, and content drift."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
import fact_rules
import write_gate
import content_drift

QA = 'The wood frog floods its cells with glucose to survive being frozen solid in winter.'
QB = 'During the freeze the frog breathing, blood flow, and heart beat cease completely.'
A = ('Intro words about amphibians. %s Researchers return each winter to study this.' % QA) * 6
B = ('A different opening about cryobiology. %s The finding was confirmed in the field.' % QB) * 6
URLA, URLB = 'https://en.wikipedia.org/w/api.php?titles=Wood_frog', 'https://animaldiversity.org/accounts/Lithobates_sylvaticus/'
PAGES = {URLA: {'status': 'ok', 'text': A}, URLB: {'status': 'ok', 'text': B}}


def _fact(claim='Wood frogs survive being frozen solid in winter.', qa=QA, qb=QB, urlb=URLB):
    return {'topic': 'wood frog freeze', 'claim': claim,
            'sources': [{'org': 'Wikipedia', 'url': URLA, 'quotes': [qa]},
                        {'org': 'Animal Diversity Web', 'url': urlb, 'quotes': [qb]}]}


class WriteGateRule(unittest.TestCase):
    def test_accepts_two_independent_verbatim_quotes(self):
        self.assertIsNone(write_gate.fact_writable(_fact(), PAGES))

    def test_requires_independence(self):
        f = _fact(urlb='https://en.wikipedia.org/w/api.php?titles=Wood_frog_2')
        self.assertIsNotNone(write_gate.fact_writable(f, PAGES))

    def test_requires_verbatim(self):
        f = _fact(qb='Wording that is simply not on the fetched page anywhere.')
        self.assertIsNotNone(write_gate.fact_writable(f, PAGES))

    def test_no_fact_is_a_problem(self):
        self.assertIsNotNone(write_gate.fact_writable(None, PAGES))


class OtherGatesStillFire(unittest.TestCase):
    def test_verbatim_gate_fires(self):
        f = _fact(qb='Not actually present in the page text at all, sorry.')
        E, W = fact_rules.check_fact(f, PAGES)
        self.assertTrue(any('not found verbatim' in e for e in E))

    def test_quote_length_gate_fires(self):
        f = _fact(qb='Too short.')
        E, W = fact_rules.check_fact(f, PAGES)
        self.assertTrue(any('quote length' in e for e in E))

    def test_numbers_gate_fires(self):
        f = _fact(claim='Wood frogs survive two full winters frozen solid.')
        E, W = fact_rules.check_fact(f, PAGES)
        self.assertTrue(any('number(s)' in e for e in E))

    def test_quantifier_scope_gate_fires(self):
        f = _fact(claim='Most frogs survive being frozen solid in winter.')
        E, W = fact_rules.check_fact(f, PAGES)
        self.assertTrue(any("'most'" in e for e in E))

    def test_owner_group_gate_fires(self):
        f = _fact(urlb='https://en.wikipedia.org/w/api.php?titles=Wood_frog_2')
        E, W = fact_rules.check_fact(f, PAGES)
        self.assertTrue(any('owner group' in e for e in E))

    def test_near_identical_wording_gate_fires(self):
        f = _fact(qb=QA)
        E, W = fact_rules.check_fact(f, PAGES)
        self.assertTrue(any('near-identical' in e for e in E))

    def test_banned_words_gate_fires(self):
        f = _fact(claim='A minister said wood frogs survive being frozen solid.')
        E, W = fact_rules.check_fact(f, PAGES)
        self.assertTrue(any('news/politics/sport' in e for e in E))

    def test_drift_gate_fires(self):
        claims = [{'id': 'c1', 'text': 'Wood frogs survive freezing.', 'sources': [{'url': URLA, 'quote': QA}]}]
        lines = [{'n': 1, 'text': 'The frog teleports across the galaxy instantly.', 'claims': ['c1']}]
        errs = content_drift.check_lines(lines, claims)
        self.assertTrue(errs)


if __name__ == '__main__':
    unittest.main()
