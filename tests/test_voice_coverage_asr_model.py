"""The voice check transcribes Nepali with a model that can read Nepali (main 2026-12-12).

Fails before the fix: whisper-small on run 48945635079's audio scored 0.00 to 0.22 exact coverage per line and
failed a reel whose voice did say the words. The 0.60 bar and the every-line rule are unchanged.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "validator"))

import voice_coverage as vc


def test_nepali_uses_medium():
    assert vc.model_for('ne') == 'medium'


def test_english_and_unknown_languages_keep_small():
    assert vc.model_for('en') == 'small'
    assert vc.model_for(None) == 'small'


def test_the_bar_is_still_sixty_percent():
    """Five of nine words heard is 0.56 and fails; six of nine is 0.67 and passes."""
    words = ['महत्वपूर्ण', 'समाचार', 'काठमाडौं', 'राप्रपाको', 'महाधिवेशन', 'आजदेखि', 'सुरुवात', 'गत्लाङको', 'प्रकाशित']
    line = ' '.join(words)
    five = vc.voice_word_counts(words[:5])
    six = vc.voice_word_counts(words[:6])
    assert vc.voice_missing_lines([{'n': 1, 'text': line}], five) == [1]
    assert vc.voice_missing_lines([{'n': 1, 'text': line}], six) == []
