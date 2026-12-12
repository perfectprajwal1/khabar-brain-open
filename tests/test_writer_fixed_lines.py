"""The writer must be told the fixed lines the code will judge it by.

Run 48875049785's repair log, stage writer, attempt 0:
  "line 9: uncited line is not one of the approved fixed lines; cite it or use an approved fixed line"
  "last line: must be the fixed sign-off, word for word"
and attempt 1 repeated both. brain.py's _fixed_lines_errors enforces exactly those two rules whenever the
workflow sets KB_FIXED_LINES=1 (khabar-brain-new-story-top.yml does), but only the REVIEWER prompt quoted the
strings; the writer prompt said uncited lines were free. A writer cannot satisfy a rule it was never given, so
every draft was rejected and every reel fell back to fact_composer, which is where the filler lines come from.
"""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'validator'))
import compact_story_prompts as c
import quote_first
import viral_rules
from fact_composer import FIXED_LIBRARY

RESEARCH = {'topic': 'Venus spins slowly', 'claims': [
    {'id': 'c1', 'text': 'Venus is the second planet', 'sources': [
        {'publisher': 'NASA', 'url': 'https://example/venus', 'quote': 'Venus is the second planet from the Sun.'}]}]}


def prompt(flag='1'):
    old = os.environ.get('KB_FIXED_LINES')
    os.environ['KB_FIXED_LINES'] = flag
    try:
        return c.writer(RESEARCH, ['curious'])
    finally:
        if old is None:
            os.environ.pop('KB_FIXED_LINES', None)
        else:
            os.environ['KB_FIXED_LINES'] = old


class WriterSeesTheFixedLines(unittest.TestCase):
    def test_the_sign_off_is_quoted_verbatim(self):
        assert viral_rules.SIGNOFF in prompt()

    def test_the_re_hook_is_quoted_verbatim(self):
        assert viral_rules.REHOOK in prompt()

    def test_every_approved_reaction_phrase_is_quoted(self):
        p = prompt()
        for phrase in FIXED_LIBRARY:
            assert phrase in p, phrase

    def test_it_says_what_happens_to_an_uncited_line(self):
        p = prompt()
        assert 'Nothing else uncited' in p

    def test_the_note_is_absent_when_the_flag_is_off(self):
        p = prompt('0')
        assert viral_rules.SIGNOFF not in p
        assert viral_rules.REHOOK not in p

    def test_the_humanizer_is_told_to_keep_them_word_for_word(self):
        old = os.environ.get('KB_FIXED_LINES')
        os.environ['KB_FIXED_LINES'] = '1'
        try:
            h = c.humanizer([{'n': 1, 'text': 'x', 'claims': ['c1'], 'emotion': 'curious', 'role': 'hook'}], RESEARCH)
        finally:
            if old is None:
                os.environ.pop('KB_FIXED_LINES', None)
            else:
                os.environ['KB_FIXED_LINES'] = old
        # the inventory lives in the writer prompt (where the draft is made); the humanizer only has to leave it alone
        assert 'comes back word for word' in h


class SentenceStartIsNotAName(unittest.TestCase):
    """Run 48875049785 rejected a line for "name ['Yet'] not in the source sentences"."""

    def test_a_sentence_opening_conjunction_is_not_a_name(self):
        assert 'Yet' not in quote_first.features('Clouds hide the ground. Yet the surface is hot.')['names']

    def test_a_real_name_is_still_a_name(self):
        # (the extractor is capital-then-lowercase, so an all-caps acronym was never in scope)
        assert 'Venus' in quote_first.features('Venus is hot.')['names']
        assert 'Venus' in quote_first.features('It is hot. Venus is hotter.')['names']

    def test_a_mid_sentence_name_is_still_a_name(self):
        assert 'Venus' in quote_first.features('The second planet is Venus and it is hot.')['names']


if __name__ == '__main__':
    unittest.main()


class TheOtherRulesTheCodeEnforces(unittest.TestCase):
    """Each of these is a check the writer can fail, so each has to be in the prompt."""

    def test_attribution_is_not_allowed_to_open_every_line(self):
        p = prompt()
        assert 'the hook carries NO attribution' in p
        assert 'No two consecutive lines open with the same word' in p

    def test_the_emotion_rule_for_name_and_number_lines_is_stated(self):
        p = prompt()
        assert 'a line with a number or a name takes only neutral, confident or warm' in p

    def test_the_humanizer_is_told_not_to_change_the_line_count(self):
        h = c.humanizer([{'n': 1, 'text': 'x', 'claims': ['c1'], 'emotion': 'curious', 'role': 'hook'}], RESEARCH)
        assert 'Never merge, split, add or drop a line' in h


class SalvageByLineNumber(unittest.TestCase):
    """A humanizer that merges lines is rejected whole; its good rewrites must still be usable."""

    ORIG = [{'n': 1, 'text': 'a', 'claims': ['c1'], 'emotion': 'curious', 'role': 'hook'},
            {'n': 2, 'text': 'b', 'claims': ['c2'], 'emotion': 'curious', 'role': 'body'}]

    def test_a_matching_line_survives_a_changed_line_count(self):
        import bounded_repair
        last = {'lines': [{'n': 2, 'text': 'B2', 'claims': ['c2'], 'emotion': 'warm', 'role': 'body'}]}
        mixed, kept = bounded_repair.salvage(self.ORIG, last, lambda v: [], match_by_n=True)
        assert kept == 1
        assert [l['text'] for l in mixed['lines']] == ['a', 'B2']

    def test_nothing_survives_when_the_mix_still_fails(self):
        import bounded_repair
        last = {'lines': [{'n': 2, 'text': 'B2', 'claims': ['c2'], 'emotion': 'warm', 'role': 'body'}]}
        mixed, kept = bounded_repair.salvage(self.ORIG, last, lambda v: ['no'], match_by_n=True)
        assert mixed is None and kept == 0

    def test_the_old_positional_rule_is_unchanged(self):
        import bounded_repair
        last = {'lines': [{'n': 2, 'text': 'B2', 'claims': ['c2'], 'emotion': 'warm', 'role': 'body'}]}
        mixed, kept = bounded_repair.salvage(self.ORIG, last, lambda v: [])
        assert mixed is None and kept == 0


class NepaliAttribution(unittest.TestCase):
    """The English draft learned to stop leading every line with the source; the Nepali stage put it back."""

    def _hits(self, texts):
        import talking_pass_ne
        lines = [{'n': i + 1, 'text': t} for i, t in enumerate(texts)]
        return [h for h in talking_pass_ne.retry_hits(lines) if 'source' in h]

    def test_three_fronted_lines_ask_for_one_repair(self):
        assert self._hits(['भेनस पृथ्वीको नराम्रो जुम्ल्याहा हो त?',
                           'नासाका अनुसार भेनसको आकार र बनावट पृथ्वीजस्तै छ।',
                           'नासा भन्छ, भेनस अरू ग्रहभन्दा उल्टो दिशामा बिस्तारै घुम्छ।',
                           'नासाका अनुसार भेनसका धेरै ठाउँको नाम महिलाको नामबाट राखिएको छ।'])

    def test_an_attribution_at_the_end_is_clean(self):
        assert not self._hits(['भेनस पृथ्वीको नराम्रो जुम्ल्याहा हो त?',
                               'भेनसको आकार र बनावट पृथ्वीजस्तै छ, नासाका अनुसार।'])
