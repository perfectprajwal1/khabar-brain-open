"""GLM glm10 (2026-12-05): WH-question hook candidates (DEF/ENUM/USE templates, WHY left out).
Every content token must be an exact claim token (never re-inflected), and every candidate must
pass the repo's own hook rules: 2-7 words, <=48 chars, one '?', first word not banned,
viral_rules.hook_errors empty, spoken-contract opening rules empty."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
import content_drift, fact_composer, viral_rules, spoken_contract

MIMIC = 'Among the animals mimicked are lionfish, sea snakes and sole.'
DIATOM = 'Diatom glass is used for polishing and filtration in industry.'


class WhHooks(unittest.TestCase):
    def test_enum_example_lands(self):
        self.assertIn('Which animals are mimicked?', fact_composer._wh_hooks(MIMIC))

    def test_use_example_lands(self):
        self.assertIn('What is Diatom glass for?', fact_composer._wh_hooks(DIATOM))

    def test_no_why_template(self):
        for text in (MIMIC, DIATOM):
            for h in fact_composer._wh_hooks(text):
                self.assertFalse(h.startswith('Why'), h)

    def test_no_reinflection_and_contract_shape(self):
        for text in (MIMIC, DIATOM):
            claim_toks = {w.strip('.,();').lower() for w in text.split()}
            for h in fact_composer._wh_hooks(text):
                self.assertTrue(2 <= len(h.split()) <= 7, h)
                self.assertTrue(len(h) <= 48, h)
                self.assertEqual(h.count('?'), 1, h)
                self.assertNotIn(h.split()[0].lower(), viral_rules.BANNED_FIRST, h)
                self.assertEqual(viral_rules.hook_errors(h), [], h)
                self.assertFalse(any(c.isdigit() for c in h), h)
                for w in h.strip('?').split():
                    lw = w.lower()
                    if len(lw) >= 4 and lw not in content_drift.STOP:
                        self.assertIn(lw, claim_toks, (h, lw))
                errs = spoken_contract.check([{'n': 1, 'text': h, 'claims': [],
                                               'emotion': 'curious', 'role': 'hook'}], long_form=False)
                self.assertEqual(errs, [], (h, errs))


if __name__ == '__main__':
    unittest.main()
