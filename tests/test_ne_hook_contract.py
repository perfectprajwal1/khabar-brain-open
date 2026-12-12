"""The Nepali writer gets an opening contract, and it says what a spoken beat is rather than only how long it is.

Run 48934450301, the first news reel to reach the writer: the opening contract in spoken_contract.py was added only
when LANG == 'en', so the Nepali writer was told nothing about line 1 and wrote the headline - "गृहमन्त्री सुधन गुरूङ
वीर अस्पताल भर्ना", six words with no verb. main: for Nepali it needs to be told what a spoken beat is, with an
example, not just a word count.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))

import spoken_contract as sc


def test_nepali_contract_states_the_same_numbers_the_validator_measures():
    for token in ('२', '७', '४८', '१८'):
        assert token in sc.CONTRACT_NE, token


def test_nepali_contract_shows_a_headline_and_a_spoken_beat():
    assert 'शीर्षक होइन' in sc.CONTRACT_NE
    assert 'नराम्रो' in sc.CONTRACT_NE and 'राम्रो' in sc.CONTRACT_NE
    # the exact failure from the run is the named counter-example
    assert 'गृहमन्त्री सुधन गुरूङ वीर अस्पताल भर्ना' in sc.CONTRACT_NE


def test_english_contract_is_untouched():
    assert 'Opening contract' in sc.CONTRACT
    assert 'CONTRACT_NE' not in sc.CONTRACT
