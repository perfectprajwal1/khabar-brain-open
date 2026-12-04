"""discover_facts.writable_problems: admission must require what the write stage needs.
pk 2026-12-04 'Fix km brain': the rule is now 2 independent sources each carrying
their OWN verbatim quote - shared wording across sources is NOT required. Candidates
whose sources lack independent verbatim quotes are still rejected at discovery time
(stage 'writable') instead of being admitted and skipped later by the write stage.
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

    def test_disjoint_sources_with_own_verbatim_quotes_now_pass(self):
        # pk 2026-12-04 rule change: no shared wording needed when each source has its own quote
        qc = 'Bees visit flowers during warm mornings in the forest understory regularly.'
        qd = 'Icebergs float northward while currents shift seasonally across the basin.'
        cand = cand_with_quote(qc)
        cand['sources'][1]['quotes'] = [qd]
        cand['claims'][0]['sources'][1]['quotes'] = [qd]
        p = pages({'https://a.example/1': DISJOINT_C, 'https://b.example/1': DISJOINT_D})
        self.assertEqual(discover_facts.writable_problems(cand, p), [])

    def test_non_verbatim_quotes_rejected(self):
        p = pages({'https://a.example/1': DISJOINT_C, 'https://b.example/1': DISJOINT_D})
        W = discover_facts.writable_problems(cand_with_quote('No such sentence anywhere on these pages.'), p)
        self.assertTrue(W)
        self.assertIn('independent', W[0])

    def test_single_usable_page_rejected(self):
        p = pages({'https://a.example/1': PAGE_A, 'https://b.example/1': 'short'})
        W = discover_facts.writable_problems(cand_with_quote(SHARED), p)
        self.assertTrue(W)
        self.assertIn('fewer than 2', W[0])


if __name__ == '__main__':
    unittest.main()
