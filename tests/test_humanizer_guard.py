"""The humanizer may not rewrite a frozen line or take a script below the band (main 2026-12-12).

Fails before the fix: run 48944258793's humanized lines kept the rewritten close and the shortened script.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

import frozen_lines_ne as fz
import humanizer_guard as hg


def _line(n, text, role='body'):
    return {'n': n, 'text': text, 'claims': ['c1'], 'emotion': 'neutral', 'role': role}


def test_humanizer_cannot_rewrite_the_frozen_signoff():
    before = [_line(1, 'गत्लाङ गाउँको पुरानो पहिचान किन हराउँदै छ?', 'hook'),
              _line(2, fz.SIGNOFF_NE, 'takeaway')]
    after = [_line(1, 'गत्लाङको पुरानो पहिचान किन हराउँदै?', 'hook'),
             _line(2, 'तपाईं के बुझ्नुहुन्छ? तल कमेन्ट गर्नुहोस्।', 'takeaway')]
    restored = hg.restore_frozen(before, after)
    assert restored == [2]
    assert after[1]['text'] == fz.SIGNOFF_NE
    assert after[0]['text'] == 'गत्लाङको पुरानो पहिचान किन हराउँदै?'  # a normal line is the humanizer's to rewrite


def test_humanizer_cannot_take_a_script_below_the_band():
    long_enough = [_line(i, 'एक दुई तीन चार पाँच छ सात आठ नौ दस') for i in range(1, 7)]
    shorter = [_line(i, 'एक दुई तीन चार पाँच छ सात') for i in range(1, 7)]
    assert hg.below_band(long_enough, shorter) is not None
    assert 'below the band' in hg.below_band(long_enough, shorter)


def test_a_short_draft_is_not_blamed_on_the_humanizer():
    """The writer already short: the length ask owns that, not the humanizer."""
    short = [_line(i, 'एक दुई तीन') for i in range(1, 7)]
    same = [_line(i, 'एक दुई तीन') for i in range(1, 7)]
    assert hg.below_band(short, same) is None


def test_an_in_band_script_passes():
    in_band = [_line(i, 'एक दुई तीन चार पाँच छ सात आठ नौ दस एघार') for i in range(1, 7)]
    assert hg.below_band(in_band, in_band) is None
