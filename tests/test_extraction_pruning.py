"""extract_quotes source pruning + prompt page ranking (2026-12-04 replay finding).

Pruning: a listed source with no extracted verbatim quote is unverified support and the
pack audit rejects the whole fact for it. extract_quotes now keeps only quote-carrying
sources; claims still need 2+ distinct quote-carrying sources, so no gate moves.

Ranking: the MAX_PAGES_PER_CAND prompt slots go to the pages with the most claim-relevant
sentences, not to URL insertion order, so enriched reference pages are not silently cut.
"""
import sys, types, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
import discover_facts as df
from fact_pack_audit import audit_fact

CLAIM = 'Wood frogs survive being frozen solid by flooding their cells with glucose.'
FROG = ('The wood frog survives being frozen solid by flooding its cells with glucose, a natural antifreeze. '
        'Researchers study this freeze tolerance each winter in Alaska. ') * 8
OTHER = ('Orbital mechanics govern satellite constellations in low earth orbit. '
         'Drag slowly decays their altitude over years. ') * 8


def _cand():
    return {'id': 'wood-frog-freeze', 'topic': 'wood frog freeze', 'claim': CLAIM,
            'sources': [{'org': 'Wikipedia', 'url': 'https://en.wikipedia.org/w/api.php?titles=Wood_frog'},
                        {'org': 'bbc.com', 'url': 'https://bbc.com/frog'},
                        {'org': 'itis.gov', 'url': 'https://itis.gov/frog'}],
            'claims': [{'id': 'c1', 'text': CLAIM,
                        'sources': [{'org': 'Wikipedia', 'url': 'https://en.wikipedia.org/w/api.php?titles=Wood_frog'},
                                    {'org': 'bbc.com', 'url': 'https://bbc.com/frog'},
                                    {'org': 'itis.gov', 'url': 'https://itis.gov/frog'}]}]}


def _pages(*urls_texts):
    return {u: {'status': 'ok', 'text': t} for u, t in urls_texts}


def _stub_llm(quotes_by_url, capture=None):
    mod = types.ModuleType('llm')

    def run(role, prompt, temperature=0.0, shape=''):
        if capture is not None:
            capture.append(prompt)
        return ({'sources': [{'url': u, 'quotes': qs} for u, qs in quotes_by_url.items()],
                 'claims': []}, {})
    mod.run = run
    sys.modules['llm'] = mod
    return mod


Q_WIKI = ['The wood frog survives being frozen solid by flooding its cells with glucose, a natural antifreeze.']
Q_BBC = ['Researchers study this freeze tolerance each winter in Alaska.']


class SourcePruning(unittest.TestCase):
    def test_quoteless_sources_dropped(self):
        cand = _cand()
        pages = _pages(('https://en.wikipedia.org/w/api.php?titles=Wood_frog', FROG),
                       ('https://bbc.com/frog', FROG), ('https://itis.gov/frog', FROG))
        _stub_llm({'https://en.wikipedia.org/w/api.php?titles=Wood_frog': Q_WIKI, 'https://bbc.com/frog': Q_BBC})
        P = df.extract_quotes(cand, pages)
        self.assertEqual(P, [])
        self.assertEqual({s['url'] for s in cand['sources']},
                         {'https://en.wikipedia.org/w/api.php?titles=Wood_frog', 'https://bbc.com/frog'})
        self.assertEqual({s['url'] for s in cand['claims'][0]['sources']},
                         {'https://en.wikipedia.org/w/api.php?titles=Wood_frog', 'https://bbc.com/frog'})
        self.assertEqual(audit_fact(cand), [])

    def test_gate_intact_when_fewer_than_two_quoted_sources(self):
        cand = _cand()
        pages = _pages(('https://en.wikipedia.org/w/api.php?titles=Wood_frog', FROG),
                       ('https://bbc.com/frog', FROG), ('https://itis.gov/frog', FROG))
        _stub_llm({'https://en.wikipedia.org/w/api.php?titles=Wood_frog': Q_WIKI})
        P = df.extract_quotes(cand, pages)
        self.assertEqual(P, [])
        self.assertTrue(any('2 or more distinct sources' in p for p in audit_fact(cand)))


class PromptRanking(unittest.TestCase):
    def test_high_overlap_page_wins_a_prompt_slot(self):
        cand = _cand()
        extra = [('https://filler%d.example/page' % i, OTHER) for i in range(6)]
        best = ('https://itis.gov/frog', FROG)
        # best page appended LAST (the enrichment order that used to cut it)
        pages = _pages(('https://en.wikipedia.org/w/api.php?titles=Wood_frog', OTHER),
                       ('https://bbc.com/frog', OTHER), *extra, best)
        seen = []
        _stub_llm({'https://itis.gov/frog': Q_WIKI}, capture=seen)
        df.extract_quotes(cand, pages)
        self.assertEqual(len(seen), 1)
        self.assertIn('https://itis.gov/frog', seen[0])
        self.assertEqual(seen[0].count('URL: '), df.MAX_PAGES_PER_CAND)


if __name__ == '__main__':
    unittest.main()
