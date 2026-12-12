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
        assert 'No other uncited line is allowed' in p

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
        assert viral_rules.SIGNOFF in h
        assert 'word for word' in h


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
