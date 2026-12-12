"""The Nepali voice proof is duration and pacing, not words heard (main 2026-12-12).

It is a weaker proof than the English word check and these tests say so by showing what it cannot catch as well as
what it can. Fails before the fix: on run 48947277928 the only Nepali proof was the word check, which failed a take
whose audio said the lines.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))

import voice_pacing as vp

# 8 lines, 67 words: the real shape of run 48947277928's script.
LINES = [
    {'n': 1, 'text': 'गत्लाङ गाउँको पुरानो पहिचान किन हराउँदै छ?'},
    {'n': 2, 'text': 'पहिले ढुङ्गाको गारो र काठको छाना नै यहाँको मुख्य चिनारी थियो।'},
    {'n': 3, 'text': '२०७२ को भूकम्पले पुराना घर भत्काएपछि पुनर्निर्माण गर्ने तरिका नै फेरियो।'},
    {'n': 4, 'text': 'काठको छाना न्यानो हुन्थ्यो, तर जस्तापातामा हिउँ जम्दा धेरै चिसो हुन्छ।'},
    {'n': 5, 'text': 'मौलिकता हराउँदा गत्लाङमा पर्यटक आउन छाडेको स्थानीयहरू भन्छन्।'},
    {'n': 6, 'text': 'केहीले चाहिँ जस्तामा कालो रङ लाएर पुरानो स्वरूप झल्काउन खोजेका छन्।'},
    {'n': 7, 'text': 'अहिले पालिकाले पर्यटन बढाउन केही राम्रा पहलहरू गरिरहेको छ।'},
    {'n': 8, 'text': 'अर्को के बुझाउने? तल कमेन्ट गर्नुहोस्।'},
]
GAPS = [(4.1, 4.5), (8.2, 8.6), (12.9, 13.3), (17.4, 17.8), (21.6, 22.0), (25.9, 26.3), (29.8, 30.2)]


def test_a_normal_take_passes():
    got = vp.proof(32.6, 0.1, 32.5, GAPS, LINES)
    assert got['ok'], got['problems']
    assert got['words'] == sum(len(l['text'].split()) for l in LINES)
    assert len(got['windows']) == 8


def test_a_dropped_line_is_caught_by_the_timeline():
    """A long hole where a line should be: the timeline has nowhere to put those words."""
    gaps = [(4.1, 9.5)] + GAPS[1:]
    got = vp.proof(32.6, 0.1, 32.5, gaps, LINES)
    assert not got['ok']
    assert any('silent hole' in p for p in got['problems'])


def test_a_truncated_tail_is_caught():
    got = vp.proof(32.6, 0.1, 27.0, GAPS[:-1], LINES)
    assert not got['ok']
    assert any('tail is missing' in p for p in got['problems'])


def test_a_take_that_is_far_too_short_is_caught():
    """A take missing several lines is far under the expected duration even if every pause looks normal."""
    got = vp.proof(18.0, 0.1, 17.9, GAPS[:3], LINES[:6])
    assert not got['ok']
    assert any('total duration' in p for p in got['problems'])


def test_it_says_plainly_that_it_is_weaker_than_the_english_check():
    got = vp.proof(32.6, 0.1, 32.5, GAPS, LINES)
    assert 'weaker' in got['proof']


def test_a_wrong_word_still_passes_which_is_why_it_is_weaker():
    """The honest limit: swap every word for a different one of the same length and the proof still passes."""
    swapped = [{'n': l['n'], 'text': ' '.join(['शब्द'] * len(l['text'].split()))} for l in LINES]
    got = vp.proof(32.6, 0.1, 32.5, GAPS, swapped)
    assert got['ok']
