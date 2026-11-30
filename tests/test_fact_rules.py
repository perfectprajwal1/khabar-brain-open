import sys, unittest, copy
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
from fact_rules import check_fact

PAD = ' filler text about the topic.' * 30
A = 'Octopuses have three functioning hearts in their body, two for the gills.'
B = 'Their cardiovascular system includes three hearts, one moves blood around.'
BASE = {'topic': 'Octopus hearts', 'claim': 'Octopuses have three hearts.',
        'sources': [{'org': 'NWF', 'url': 'https://www.nwf.org/a', 'quotes': ['Octopuses have three functioning hearts']},
                    {'org': 'NatGeo', 'url': 'https://education.nationalgeographic.org/b', 'quotes': ['Their cardiovascular system includes three hearts']}]}
PAGES = {'https://www.nwf.org/a': {'status': 'ok', 'text': A + PAD}, 'https://education.nationalgeographic.org/b': {'status': 'ok', 'text': B + PAD}}


def run(fact=None, pages=None):
    return check_fact(fact or BASE, pages or PAGES)[0]


class T(unittest.TestCase):
    def test_good(self): self.assertEqual(run(), [])
    def test_403_is_unverified(self):
        p = copy.deepcopy(PAGES); p['https://www.nwf.org/a'] = {'status': 'HTTP Error 403: Forbidden', 'text': ''}
        self.assertTrue(any('UNVERIFIED' in e for e in run(pages=p)))
    def test_quote_missing(self):
        f = copy.deepcopy(BASE); f['sources'][0]['quotes'] = ['Octopuses have four functioning hearts']
        self.assertTrue(any('not found verbatim' in e for e in run(f)))
    def test_same_owner(self):
        f = copy.deepcopy(BASE); f['sources'][0]['url'] = 'https://www.noaa.gov/a'; f['sources'][1]['url'] = 'https://www.weather.gov/b'
        p = {'https://www.noaa.gov/a': PAGES['https://www.nwf.org/a'], 'https://www.weather.gov/b': PAGES['https://education.nationalgeographic.org/b']}
        self.assertTrue(any('share an owner group' in e for e in run(f, p)))
    def test_number_mismatch(self):
        f = copy.deepcopy(BASE); f['claim'] = 'Octopuses have four hearts.'
        self.assertTrue(any('not in this source' in e for e in run(f)))
    def test_digit_mismatch(self):
        f = copy.deepcopy(BASE); f['claim'] = 'A baby has 300 bones.'
        self.assertTrue(any('not in this source' in e for e in run(f)))
    def test_broader_scope(self):
        f = copy.deepcopy(BASE); f['claim'] = 'All octopuses have three hearts.'
        self.assertTrue(any("claim says 'all'" in e for e in run(f)))
    def test_copied_wording(self):
        f = copy.deepcopy(BASE); f['sources'][1]['quotes'] = ['Octopuses have three functioning hearts']
        p = copy.deepcopy(PAGES); p['https://education.nationalgeographic.org/b']['text'] = A + PAD
        self.assertTrue(any('near-identical' in e for e in run(f, p)))
    def test_short_quote(self):
        f = copy.deepcopy(BASE); f['sources'][0]['quotes'] = ['three hearts']
        self.assertTrue(any('quote length' in e for e in run(f)))
    def test_one_source(self):
        f = copy.deepcopy(BASE); f['sources'] = f['sources'][:1]
        self.assertTrue(any('2 or more' in e for e in run(f)))
    def test_politics(self):
        f = copy.deepcopy(BASE); f['claim'] = 'The election has three hearts.'
        self.assertTrue(any('news/politics' in e for e in run(f)))
    def test_thin_page(self):
        p = copy.deepcopy(PAGES); p['https://www.nwf.org/a']['text'] = A
        self.assertTrue(any('UNVERIFIED' in e for e in run(pages=p)))

if __name__ == '__main__': unittest.main()
