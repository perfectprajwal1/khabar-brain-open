"""The news writer is told the line count and the word band the validator measures.

Run 48938122029: a good Gatlhung script died on length alone - five lines and 39 words against 6 to 11 lines and 65 to
85 - because the prompt said "fewer fuller sentences" and never said how many lines or how many words.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))

import word_band


def test_the_sentence_carries_the_band_the_validator_uses():
    text = word_band.news_length_brief('ne')
    lo, hi = word_band.band('ne')
    assert str(lo) in text and str(hi) in text, text


def test_it_states_the_six_line_minimum_and_what_four_propositions_means():
    text = word_band.news_length_brief('ne')
    assert 'SIX spoken lines' in text
    assert 'four fuller lines' in text
    assert 'stops before the voice' in text


def test_it_names_the_aim_inside_the_band():
    """Run 48938514091: six lines but 53 words against 65-85. The band alone was not enough, so the prompt names the
    middle of it and says to count."""
    text = word_band.news_length_brief('ne')
    lo, hi = word_band.band('ne')
    assert 'aim for about %d' % (hi - 3) in text
    assert 'Count the words' in text
    assert '12 to 18 words each' in text
