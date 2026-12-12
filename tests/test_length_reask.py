"""One second ask when the only thing wrong with a Nepali news draft is its length.

Run 48939351931: six lines, all gates green, 61 spoken words against a floor of 65, refused by the validator with no
chance to fix it. main 2026-12-12: the writer gets told the number it is measured against and one second ask; the band
stays exactly where pk put it.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))

import length_reask as lr
import word_band


def _lines(n_words, count=6):
    per = n_words // count
    out = [{'n': i + 1, 'text': ' '.join(['शब्द'] * per)} for i in range(count)]
    out[-1]['text'] += ' ' + ' '.join(['शब्द'] * (n_words - per * count))
    return out


def test_a_short_draft_asks_for_a_second_try():
    assert lr.needed(_lines(61), 'ne')


def test_a_draft_inside_the_band_does_not():
    lo, hi = word_band.band('ne')
    assert not lr.needed(_lines(lo + 4), 'ne')
    assert not lr.needed(_lines(hi - 2), 'ne')


def test_the_ask_carries_the_measured_count_and_the_band():
    lines = _lines(61)
    text = lr.ask_text('PROMPT', lines, 'ne')
    lo, hi = word_band.band('ne')
    assert 'your draft was 61 spoken words' in text
    assert ('%d to %d' % (lo, hi)) in text
    assert 'never add a fact' in text


def test_the_band_is_untouched():
    """The one thing this change must not do."""
    assert word_band.band('ne') == (65, 85)


def test_the_answer_may_be_a_bare_array():
    """Run 48941511200: the ask came back as a list and the caller called .get on it."""
    assert lr.lines_from([{'n': 1, 'text': 'x'}]) == [{'n': 1, 'text': 'x'}]
    assert lr.lines_from({'lines': [{'n': 1, 'text': 'y'}]}) == [{'n': 1, 'text': 'y'}]
    assert lr.lines_from({'lines': []}) is None
    assert lr.lines_from(None) is None
