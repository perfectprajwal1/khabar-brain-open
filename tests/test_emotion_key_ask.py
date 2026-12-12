"""An invented emotion key gets one ask with the exact list, and the words are never touched.

Runs 48935975224 and 48939814179 both died on "emotion 'concerned' is not in assets/voice/styles.json" after the prompt
had listed the keys. The hard stop stays (no silent remap); the writer is asked once, with the list.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))

import emotion_rules as er

STYLES = {'calm': 'slow', 'serious': 'flat', 'confident': 'steady'}
LINES = [{'n': 1, 'text': 'गत्लाङको पहिचान किन हराउँदै छ?', 'emotion': 'concerned'},
         {'n': 2, 'text': 'काठको छाना हटाउँदा चिसो बढ्यो।', 'emotion': 'serious'}]


def test_the_ask_names_every_key_and_forbids_new_words():
    text = er.key_fix_prompt(LINES, STYLES)
    for key in STYLES:
        assert key in text
    assert 'Do not change the words' in text
    assert 'Do not invent a key' in text


def test_an_answered_key_outside_the_list_is_ignored():
    out = er.apply_keys(LINES, {'emotions': [{'n': 1, 'emotion': 'concerned'}], 'keys': set(STYLES)})
    assert out[0]['emotion'] == 'concerned'      # unchanged: the check still decides, nothing is remapped


def test_a_valid_answer_is_applied_and_words_are_untouched():
    out = er.apply_keys(LINES, {'emotions': [{'n': 1, 'emotion': 'calm'}], 'keys': set(STYLES)})
    assert out[0]['emotion'] == 'calm'
    assert out[0]['text'] == LINES[0]['text']
    assert out[1]['emotion'] == 'serious'


def test_emotion_error_is_a_systemexit_so_the_ask_must_catch_systemexit():
    """Run 48940260086: the ask never fired because EmotionError derives from SystemExit and the handler caught
    Exception. This pins the class relationship the handler depends on."""
    assert issubclass(er.EmotionError, SystemExit)
    try:
        er.enforce([{'n': 1, 'text': 'काठको छाना हटाउँदा चिसो बढ्यो।', 'emotion': 'concerned'}], STYLES)
    except SystemExit as exc:
        assert 'is not in assets/voice/styles.json' in str(exc)
    else:
        raise AssertionError('an invented key must stop the run')
