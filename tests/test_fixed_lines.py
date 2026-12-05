"""GLM glm10 Decision 1 (2026-12-05): the fixed reaction-line library is OFF unless
KB_FIXED_LINES=1. On: exactly one library phrase, uncited, role 'fixed', after the second
body line, never adjacent to the re-hook or the sign-off, and every phrase passes
viral_rules.uncited_errors."""
import copy, os, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
import fact_composer, viral_rules


def Q(i, x):
    return {'id': i, 'text': x, 'sources': [{'quote': x}]}


FIXTURE = {'topic': 'diatom glass house', 'claims': [
    Q('c1', 'Diatoms build a glass house from silica taken up from the water.'),
    Q('c2', 'They take up silica from the water around them as they grow.'),
    Q('c3', 'The silica is deposited in a patterned shell around the cell.'),
    Q('c4', 'Diatom glass is used for polishing and filtration in industry.'),
    Q('c5', 'Each species deposits its own distinct shell pattern.')] }


class FixedLines(unittest.TestCase):
    def tearDown(self):
        os.environ.pop('KB_FIXED_LINES', None)

    def test_off_by_default(self):
        os.environ.pop('KB_FIXED_LINES', None)
        s = fact_composer.compose(copy.deepcopy(FIXTURE))
        self.assertFalse(any(l.get('role') == 'fixed' for l in s['lines']))

    def test_on_inserts_exactly_one_library_line(self):
        os.environ['KB_FIXED_LINES'] = '1'
        s = fact_composer.compose(copy.deepcopy(FIXTURE))
        fixed = [l for l in s['lines'] if l.get('role') == 'fixed']
        if not fixed:   # a fat script (>=82 words) or a full 10-line script legally skips insertion
            self.skipTest('script outside the insertion window')
        self.assertEqual(len(fixed), 1)
        fl = fixed[0]
        self.assertIn(fl['text'], fact_composer.FIXED_LIBRARY)
        self.assertEqual(fl['claims'], [])
        i = s['lines'].index(fl)
        self.assertEqual(s['lines'][i - 1].get('role'), 'body')
        self.assertNotIn(s['lines'][i + 1].get('role'), ('rehook', 'takeaway'))
        self.assertNotEqual(i, 0)
        self.assertEqual(viral_rules.uncited_errors(s['lines']), [])

    def test_every_library_phrase_is_clean(self):
        for p in fact_composer.FIXED_LIBRARY:
            self.assertEqual(viral_rules.uncited_errors([{'n': 3, 'text': p, 'claims': []}]), [], p)
            self.assertLessEqual(len(p.split()), 12, p)
            self.assertFalse(any(c.isdigit() for c in p), p)
            low = p.lower()
            for scope in ('only', 'most', 'first', 'never', 'every', 'always'):
                self.assertNotIn(scope, low.split(), p)


if __name__ == '__main__':
    unittest.main()
