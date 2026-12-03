"""discover_facts.writable_problems: admission must require what the write stage needs.
A candidate whose fetched sources share no verbatim cross-source span is rejected at
discovery time (stage 'writable') instead of being admitted and M01-skipped later,
which burned the whole run's story slot (run 47226906976, glass-sponge-fiber-optics).
Synthetic pages only - no network, no model."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import discover_facts

SHARED = 'The sponge builds a glass skeleton made of fused silica fibers underwater.'
PAGE_A = ('Deep sea research summary. ' + SHARED + ' Scientists study these animals carefully. '
          'Many research teams published measurements of the fibers last year. ') * 12
PAGE_B = ('A natural history magazine article. ' + SHARED + ' Engineers admire the natural structure. '
          'The fibers guide light in a way manufactured fiber cannot match easily. ') * 12
DISJOINT_C = ('Completely unrelated vocabulary about orchids and pollination and tropical canopy ecology. '
              'Bees visit flowers during warm mornings in the forest understory regularly. ') * 14
DISJOINT_D = ('Another text about glaciers calving into cold fjords with sediment plumes drifting. '
              'Icebergs float northward while currents shift seasonally across the basin. ') * 14


def pages(d):
    return {u: {'status': 'ok', 'text': t} for u, t in d.items()}


def cand_with_quote(q):
    return {'id': 'x-topic', 'topic': 'X topic', 'claim': q, 'category': 'science',
            'sources': [{'org': 'a.example', 'url': 'https://a.example/1', 'quotes': [q]},
                        {'org': 'b.example', 'url': 'https://b.example/1', 'quotes': [q]}],
            'claims': [{'id': 'c1', 'text': q, 'sources': [
                {'org': 'a.example', 'url': 'https://a.example/1', 'quotes': [q]},
                {'org': 'b.example', 'url': 'https://b.example/1', 'quotes': [q]}]}]}


class WritableProblems(unittest.TestCase):
    def test_shared_span_passes(self):
        p = pages({'https://a.example/1': PAGE_A, 'https://b.example/1': PAGE_B})
        self.assertEqual(discover_facts.writable_problems(cand_with_quote(SHARED), p), [])

    def test_disjoint_sources_rejected(self):
        p = pages({'https://a.example/1': DISJOINT_C, 'https://b.example/1': DISJOINT_D})
        W = discover_facts.writable_problems(cand_with_quote('No shared span anywhere in this claim text.'), p)
        self.assertTrue(W)
        self.assertIn('no verbatim cross-source span', W[0])

    def test_single_usable_page_rejected(self):
        p = pages({'https://a.example/1': PAGE_A, 'https://b.example/1': 'short'})
        W = discover_facts.writable_problems(cand_with_quote(SHARED), p)
        self.assertTrue(W)
        self.assertIn('fewer than 2', W[0])


if __name__ == '__main__':
    unittest.main()
