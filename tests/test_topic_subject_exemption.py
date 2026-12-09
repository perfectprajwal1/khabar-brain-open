"""Prep for pk's decision (NOT approved yet): the reel's own topic words are exempt
from the cited-quote word checks - excerpted quotes never rename their subject.
Everything else (numbers, non-topic words, entities) stays strict."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import content_drift
import quote_first


CLAIMS = [{'id': 'c1', 'text': 'has block-like poops because of the shape of its intestines',
           'sources': [{'quote': 'has block-like poops because of the shape of its intestines'}]}]


def test_topic_words_exempt_in_drift_check():
    lines = [{'n': 1, 'text': 'Wombats poop cubes because of their intestines', 'claims': ['c1']}]
    assert content_drift.check_lines(lines, CLAIMS, topic='Wombats poop cubes') == []


def test_non_topic_words_still_rejected():
    lines = [{'n': 1, 'text': 'Wombats have clever geometry', 'claims': ['c1']}]
    problems = content_drift.check_lines(lines, CLAIMS, topic='Wombats poop cubes')
    assert problems and 'clever' in problems[0][1] and 'geometry' in problems[0][1]


def test_topic_name_exempt_in_quote_support_names():
    errs = quote_first.line_supported('Wombats shape their poop into cubes',
                                      ['has block-like poops because of the shape of its intestines'],
                                      topic='Wombats poop cubes')
    assert not any('name' in e for e in errs), errs


def test_other_names_still_rejected():
    errs = quote_first.line_supported('Marzluff proved wombats shape cubes',
                                      ['has block-like poops because of the shape of its intestines'],
                                      topic='Wombats poop cubes')
    assert any('name' in e for e in errs)
