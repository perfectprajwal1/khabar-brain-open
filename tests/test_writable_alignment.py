"""writable_problems must judge the same pages the write stage fetches: the fact's
listed sources only (brain.py fetches F['sources']). Run 47254888848 admitted 3 topics
whose cross-source span lived on enriched pages extraction had pruned; all 3 were
M01-skipped by the write stage and the run produced 0 videos."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import discover_facts as df

SPAN = 'the quick brown fox jumps over the lazy dog near the river bank'
A = ('Alpha page. %s. More alpha words about frogs and freezing temperatures in winter.' % SPAN) * 6
B = ('Beta page. %s. Extra beta words about glucose and cells and thawing in spring.' % SPAN) * 6
C = ('Gamma page. %s. Gamma tail about universities and research stations across Alaska.' % SPAN) * 6
D = ('Delta page with no shared wording at all. Completely different sentences about glaciers.') * 8


class WritableAlignment(unittest.TestCase):
    def _cand(self, urls):
        return {'id': 'x', 'topic': 'x', 'claim': 'x',
                'sources': [{'org': u, 'url': u, 'quotes': ['q']} for u in urls],
                'claims': []}

    def test_span_on_unlisted_page_does_not_make_it_writable(self):
        # sources list only A and D (no shared span); C shares a span with A but is NOT
        # a listed source, so the write stage would never fetch it.
        cand = self._cand(['https://a.example/p', 'https://d.example/p'])
        pages = {u: {'status': 'ok', 'text': t} for u, t in
                 [('https://a.example/p', A), ('https://c.example/p', C), ('https://d.example/p', D)]}
        P = df.writable_problems(cand, pages)
        self.assertTrue(P, 'must reject: the only span is on a page the write stage never fetches')

    def test_span_between_listed_sources_passes(self):
        cand = self._cand(['https://a.example/p', 'https://b.example/p'])
        pages = {u: {'status': 'ok', 'text': t} for u, t in
                 [('https://a.example/p', A), ('https://b.example/p', B)]}
        P = df.writable_problems(cand, pages)
        self.assertEqual(P, [])


if __name__ == '__main__':
    unittest.main()
