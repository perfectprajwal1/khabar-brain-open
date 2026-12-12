"""A semantic review that answers with the line text is still a review of those lines.

Run 48937691364: the review came back about the right script, every entry carrying the line TEXT and no `n`, so the gate
saw five checks with n=None against lines 1..5 and stopped the run as "review incomplete". The review was complete.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))

from emotion_rules import match_checks_to_lines

LINES = [{'n': 1, 'text': 'गत्लाङ गाउँको पुरानो पहिचान किन हराउँदै छ?'},
         {'n': 2, 'text': '२०७२ सालको भूकम्पपछि यहाँका काठे घर जस्तापाताले बदलिए।'}]


def test_a_check_with_the_line_text_gets_its_number():
    checks = [{'line': LINES[0]['text'], 'supported': True, 'reason': 'nonfactual question'},
              {'line': LINES[1]['text'].rstrip('।'), 'supported': True, 'reason': 'stated in c1'}]
    got = match_checks_to_lines(checks, LINES)
    assert [c['n'] for c in got] == [1, 2]
    assert all(c['supported'] is True for c in got)


def test_a_check_that_matches_no_line_stays_unmatched():
    got = match_checks_to_lines([{'line': 'केही अरु वाक्य।', 'supported': True}], LINES)
    assert got[0]['n'] is None


def test_a_check_that_already_has_a_number_is_untouched():
    got = match_checks_to_lines([{'n': 2, 'supported': False, 'reason': 'not in the quotes'}], LINES)
    assert got[0] == {'n': 2, 'supported': False, 'reason': 'not in the quotes'}


def test_an_unsupported_verdict_is_still_unsupported():
    got = match_checks_to_lines([{'line': LINES[1]['text'], 'supported': False}], LINES)
    assert got[0]['n'] == 2 and got[0]['supported'] is False
