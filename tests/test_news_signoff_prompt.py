"""The news writer is told the exact frozen closing line.

Run 48943795926: the script passed the validator and the presenter gate refused it - "the close is not the frozen
sign-off". The rule is real; the prompt now states it with the same constant the gate uses.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

import frozen_lines_ne


def test_the_frozen_signoff_is_the_one_the_presenter_checks():
    assert frozen_lines_ne.SIGNOFF_NE == 'अर्को के बुझाउने? तल कमेन्ट गर्नुहोस्।'


def test_the_writer_prompt_carries_it_word_for_word():
    src = (ROOT / 'scripts' / 'brain.py').read_text(encoding='utf-8')
    assert 'CLOSING: the last line must be exactly this frozen sign-off' in src
    assert '_fl.SIGNOFF_NE' in src
