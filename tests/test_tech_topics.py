"""pk 2026-12-04 8:38 AM 'post ai facts': discovery may propose evergreen technology/AI
facts (category tech) alongside the science categories. Guardrails stay: the prompt bans
product launches, company news, release dates, prices and people, and every admission
gate (shape, extraction, audit, live evidence, writable) is untouched."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import discover_facts as df


class TechTopics(unittest.TestCase):
    def test_prompt_offers_tech_category(self):
        self.assertIn('science|tech', df.PROPOSE_PROMPT)

    def test_prompt_scopes_tech_to_evergreen(self):
        p = df.PROPOSE_PROMPT
        self.assertIn('Technology facts', p)
        self.assertIn('computing and AI', p)
        self.assertIn('Never product launches', p)
        self.assertIn('well documented on Wikipedia', p)

    def test_no_news_words_rule_still_present(self):
        self.assertIn('No politics, news, celebrities', df.PROPOSE_PROMPT)


if __name__ == '__main__':
    unittest.main()
