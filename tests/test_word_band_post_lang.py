"""A reel voiced in Nepali needs a higher English floor, or its rendering lands under the Nepali floor.

Measured on venus-nasa-facts through the production path: English 79 -> Nepali 67, English 72 -> Nepali 61. The
Nepali rendering lands 11 to 12 words under its English draft, so an English draft legally inside 75-95 can
render under the Nepali floor of 65 (run 48923450434 died exactly there). pk's 65 to 85 does not move; the
English floor for a Nepali reel does.
"""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import word_band as wb


class PostLangFloor(unittest.TestCase):
    def setUp(self):
        self._old = os.environ.pop('KB_POST_LANG', None)

    def tearDown(self):
        os.environ.pop('KB_POST_LANG', None)
        if self._old is not None:
            os.environ['KB_POST_LANG'] = self._old

    def test_an_english_reel_keeps_its_band(self):
        assert wb.band('en') == (75, 95)

    def test_a_nepali_reel_raises_the_english_floor(self):
        os.environ['KB_POST_LANG'] = 'ne'
        assert wb.band('en') == (78, 95)
        assert wb.target('en') == 86

    def test_the_nepali_band_never_moves(self):
        os.environ['KB_POST_LANG'] = 'ne'
        assert wb.band('ne') == (65, 85)

    def test_the_refusal_message_quotes_the_raised_floor(self):
        os.environ['KB_POST_LANG'] = 'ne'
        assert '78-95' in wb.message(72, 'en')

    def test_the_floor_is_the_measured_loss(self):
        os.environ['KB_POST_LANG'] = 'ne'
        assert wb.POST_FLOOR['ne'] == wb.band('ne')[0] + 13 or wb.POST_FLOOR['ne'] >= wb.band('ne')[0] + 11


if __name__ == '__main__':
    unittest.main()
