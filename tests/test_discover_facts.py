#!/usr/bin/env python3
"""Offline tests for scripts/discover_facts.py - no network, no model."""
import json, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts')); sys.path.insert(0, str(ROOT / 'validator'))
import discover_facts as D


def cand(**kw):
    base = {
        'id': 'axolotl-regrow', 'topic': 'Axolotls regrow their hearts',
        'claim': 'Axolotls can regrow damaged heart tissue.',
        'category': 'animal',
        'sources': [
            {'org': 'Live Science', 'url': 'https://www.livescience.com/axolotl-regrow.html', 'quotes': ['axolotls can regrow damaged heart tissue over time']},
            {'org': 'Nature', 'url': 'https://www.nature.com/articles/axolotl-heart.html', 'quotes': ['the axolotl regenerates its heart without scarring']},
        ],
        'claims': [
            {'id': 'c1', 'text': 'Axolotls can regrow damaged heart tissue.', 'sources': [
                {'org': 'Live Science', 'url': 'https://www.livescience.com/axolotl-regrow.html', 'quotes': ['axolotls can regrow damaged heart tissue over time']},
                {'org': 'Nature', 'url': 'https://www.nature.com/articles/axolotl-heart.html', 'quotes': ['the axolotl regenerates its heart without scarring']}]},
            {'id': 'c2', 'text': 'Regrown hearts work normally.', 'sources': [
                {'org': 'Live Science', 'url': 'https://www.livescience.com/axolotl-regrow.html', 'quotes': ['regrown hearts beat and function normally']},
                {'org': 'Nature', 'url': 'https://www.nature.com/articles/axolotl-heart.html', 'quotes': ['the new tissue works like the original']}]},
        ],
        'do_not_state': ['that humans could do this'],
    }
    base.update(kw)
    return base


class OfflineProblems(unittest.TestCase):
    def test_clean_candidate_passes(self):
        self.assertEqual(D.offline_problems(cand(), {'wombat'}, ['Wombats poop cubes']), [])

    def test_duplicate_id_rejected(self):
        P = D.offline_problems(cand(), {'axolotl-regrow'}, ['x'])
        self.assertTrue(any('already in the pack' in p for p in P))

    def test_bad_scope_rejected(self):
        P = D.offline_problems(cand(claim='The minister said axolotls vote in elections'), {'wombat'}, ['x y z'])
        self.assertTrue(any('banned scope' in p for p in P))

    def test_covered_topic_rejected(self):
        P = D.offline_problems(cand(topic='Wombats and their cube poop'), {'wombat'}, ['Wombats poop cubes'])
        self.assertTrue(any('too close' in p for p in P))

    def test_single_source_claim_rejected(self):
        c = cand()
        c['claims'][1]['sources'] = c['claims'][1]['sources'][:1]
        P = D.offline_problems(c, {'wombat'}, ['x'])
        self.assertTrue(any('2 or more distinct sources' in p for p in P))

    def test_missing_quote_rejected(self):
        c = cand()
        c['claims'][0]['sources'][0]['quotes'] = []
        P = D.offline_problems(c, {'wombat'}, ['x'])
        self.assertTrue(any('no supporting quote' in p for p in P))


class ShapeProblems(unittest.TestCase):
    def test_few_urls_rejected_before_fetch(self):
        c = cand()
        c['sources'] = c['sources'][:1]
        P = D.shape_problems(c, {'wombat'}, ['x'])
        self.assertTrue(any('fewer than 2 source URLs' in p for p in P))

    def test_claim_without_urls_rejected_before_fetch(self):
        c = cand()
        c['claims'][0]['sources'] = []
        P = D.shape_problems(c, {'wombat'}, ['x'])
        self.assertTrue(any('fewer than 2 source URLs' in p for p in P))


class Extraction(unittest.TestCase):
    def _pages(self):
        return {
            'https://www.livescience.com/axolotl-regrow.html': {'status': 'ok', 'text': 'x ' * 300 + 'axolotls can regrow damaged heart tissue over time and regrown hearts beat and function normally'},
            'https://www.nature.com/articles/axolotl-heart.html': {'status': 'ok', 'text': 'y ' * 300 + 'the axolotl regenerates its heart without scarring and the new tissue works like the original'},
        }

    def test_quotes_attached_from_fetched_pages(self):
        import llm
        reply = {'sources': [
            {'url': 'https://www.livescience.com/axolotl-regrow.html', 'quotes': ['axolotls can regrow damaged heart tissue over time']},
            {'url': 'https://www.nature.com/articles/axolotl-heart.html', 'quotes': ['the axolotl regenerates its heart without scarring']}],
            'claims': [
                {'id': 'c1', 'sources': [
                    {'url': 'https://www.livescience.com/axolotl-regrow.html', 'quotes': ['axolotls can regrow damaged heart tissue over time']},
                    {'url': 'https://www.nature.com/articles/axolotl-heart.html', 'quotes': ['the axolotl regenerates its heart without scarring']}]},
                {'id': 'c2', 'sources': [
                    {'url': 'https://www.livescience.com/axolotl-regrow.html', 'quotes': ['regrown hearts beat and function normally']},
                    {'url': 'https://www.nature.com/articles/axolotl-heart.html', 'quotes': ['the new tissue works like the original']}]}]}
        orig = llm.run
        llm.run = lambda *a, **k: (reply, {'provider': 'stub'})
        try:
            c = cand()
            self.assertEqual(D.extract_quotes(c, self._pages()), [])
            self.assertTrue(all(s['quotes'] for s in c['sources']))
            self.assertTrue(all(s['quotes'] for cl in c['claims'] for s in cl['sources']))
        finally:
            llm.run = orig

    def test_no_quote_for_top_claim_rejects(self):
        import llm
        orig = llm.run
        llm.run = lambda *a, **k: ({'sources': [], 'claims': []}, {'provider': 'stub'})
        try:
            P = D.extract_quotes(cand(), self._pages())
            self.assertTrue(any('no verbatim quote' in p for p in P))
        finally:
            llm.run = orig


class RepairAndOverlap(unittest.TestCase):
    def test_curly_quote_repaired_to_page_substring(self):
        page = "Intro. The Moon exerts a gravitational pull on Earth’s oceans. Tides rise."
        q = "The Moon exerts a gravitational pull on Earth's oceans."
        self.assertEqual(D.repair_quote(q, page), "The Moon exerts a gravitational pull on Earth’s oceans.")

    def test_real_difference_not_repaired(self):
        page = 'Honey has a pH between 3 and 4.5 and is very acidic.'
        q = 'Honey never spoils because of magic.'
        self.assertEqual(D.repair_quote(q, page), q)

    def test_generic_word_overlap_does_not_reject(self):
        c = cand(topic='Sharks are older than trees', claim='Sharks existed before trees.')
        P = D.shape_problems(c, {'wombat'}, ['A day on Venus is longer than its year'])
        self.assertFalse(any('too close' in p for p in P))

    def test_real_overlap_still_rejects(self):
        c = cand(topic='Wombats produce cube poop', claim='Wombat poop is cube shaped.')
        P = D.shape_problems(c, {'wombat2'}, ['Wombats poop cubes'])
        self.assertTrue(any('too close' in p for p in P))


class LiveGate(unittest.TestCase):
    def test_verbatim_quote_rule_applies(self):
        """The live check must fail a quote that is not verbatim on the page (stubbed page)."""
        c = cand()
        pages = {
            'https://www.livescience.com/axolotl-regrow.html': {'status': 'ok', 'text': 'x ' * 300 + 'axolotls can regrow damaged heart tissue over time'},
            'https://www.nature.com/articles/axolotl-heart.html': {'status': 'ok', 'text': 'y ' * 300 + 'completely different wording about regeneration'},
        }
        import fact_rules
        E, W = fact_rules.check_fact(c, pages)
        self.assertTrue(E, 'a non-verbatim quote must produce errors')


if __name__ == '__main__':
    unittest.main()
