"""GLM 2026-12-05 fixes 2 and 4: the writer prompt shows the quoted evidence and the strict
word rule; the humanizer prompt carries the drop-only rule and the 75-95 word band on all paths."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
from compact_story_prompts import writer, humanizer

RESEARCH = {'topic': 'mars', 'do_not_state': [], 'claims': [
    {'id': 'c1', 'text': 'Mars is a rocky planet.',
     'sources': [{'publisher': 'NASA', 'url': 'https://example.test/x',
                  'quote': 'Mars is a rocky planet orbiting the sun.'}]}]}
LINES = [{'n': 1, 'text': 'Mars is a rocky planet', 'claims': ['c1'], 'emotion': 'curious', 'role': 'hook'}]


def test_writer_prompt_shows_the_quotes():
    p = writer(RESEARCH, ['curious'])
    assert 'Mars is a rocky planet orbiting the sun.' in p


def test_writer_prompt_has_scope_word_rule_and_word_band():
    p = writer(RESEARCH, ['curious'])
    assert 'only, first, most, about' in p
    assert '75-95' in p


def test_humanizer_prompt_has_drop_only_rule_and_word_band():
    p = humanizer(LINES, RESEARCH)
    assert 'adding or replacing content words is not' in p
    assert '75 and 95' in p
