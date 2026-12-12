"""One schema-invalid humanizer answer must not burn the topic's whole call budget.

Run 48923450434, the full venus build:
  bounded_repair: validator crashed in stage humanizer on attempt 0: ValueError: Invalid writer line schema at1
  Script fallback fired: humanizer rejected ... Topic3 text-generation-call budget exhausted
The humanizer is a REWRITE of lines the pipeline already holds, so a dropped role or a missing claims list can
come from the input instead of costing an attempt. Nothing about the text is loosened.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import strict_evidence as se

ORIG = [{'n': 1, 'text': 'a', 'claims': ['c1'], 'emotion': 'curious', 'role': 'hook'},
        {'n': 2, 'text': 'b', 'claims': ['c2'], 'emotion': 'warm', 'role': 'body'}]


class FallbackFillsTheStructure(unittest.TestCase):
    def test_a_dropped_role_and_claims_come_from_the_input(self):
        out = se.normalize_script({'lines': [{'n': 1, 'text': 'A'}, {'n': 2, 'text': 'B', 'claims': ['c2']}]}, ORIG)
        assert out['lines'][0]['claims'] == ['c1']
        assert out['lines'][0]['role'] == 'hook'
        assert out['lines'][0]['emotion'] == 'curious'
        assert out['lines'][1]['role'] == 'body'

    def test_the_text_is_never_invented(self):
        out = se.normalize_script({'lines': [{'n': 1, 'text': 'A'}, {'n': 2, 'text': 'B'}]}, ORIG)
        assert [l['text'] for l in out['lines']] == ['A', 'B']

    def test_an_empty_line_still_fails(self):
        with self.assertRaises(ValueError):
            se.normalize_script({'lines': [{'n': 1, 'text': ''}]}, ORIG)

    def test_a_renumbered_line_still_fails(self):
        with self.assertRaises(ValueError):
            se.normalize_script({'lines': [{'n': 1, 'text': 'x'}, {'n': 3, 'text': 'y'}]}, ORIG)

    def test_without_a_fallback_the_old_rule_is_unchanged(self):
        with self.assertRaises(ValueError):
            se.normalize_script({'lines': [{'n': 1, 'text': 'A'}]})

    def test_a_bare_line_list_still_works(self):
        out = se.normalize_script([{'n': 1, 'text': 'A'}], ORIG)
        assert out['lines'][0]['role'] == 'hook'


if __name__ == '__main__':
    unittest.main()
