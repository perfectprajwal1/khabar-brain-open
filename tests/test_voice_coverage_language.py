"""A Nepali line with words missing is caught (main, audit 2026-12-12).

The old check transcribed every reel as English and tokenized with [a-z']+. A Nepali line tokenized to an empty list,
and an empty list scored 1.0, so every Nepali reel passed the voice check without it meaning anything.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "validator"))

import voice_coverage as vc


def test_devanagari_is_tokenized():
    assert vc.voice_tokens("राप्रपाको महाधिवेशन आजदेखि") == ["राप्रपाको", "महाधिवेशन", "आजदेखि"]


def test_a_nepali_line_the_voice_did_not_say_is_caught():
    heard = vc.voice_word_counts(["राप्रपाको"])
    lines = [{"n": 1, "text": "राप्रपाको महाधिवेशन आजदेखि काठमाडौंमा सुरु हुँदैछ"}]
    assert vc.voice_missing_lines(lines, heard) == [1]


def test_a_nepali_line_the_voice_said_passes():
    line = "राप्रपाको महाधिवेशन आजदेखि काठमाडौंमा सुरु हुँदैछ"
    heard = vc.voice_word_counts(line.split())
    assert vc.voice_missing_lines([{"n": 1, "text": line}], heard) == []


def test_english_behaviour_is_unchanged():
    line = "Mount Everest is 8848 metres above the sea"
    heard = vc.voice_word_counts("Mount Everest is 8848 metres above the sea".split())
    assert vc.voice_missing_lines([{"n": 1, "text": line}], heard) == []
    partial = vc.voice_word_counts(["Mount"])
    assert vc.voice_missing_lines([{"n": 1, "text": line}], partial) == [1]


def test_hyphen_collapse_still_passes():
    line = "the nano-scale structure scatters light"
    heard = vc.voice_word_counts("the nanoscale structure scatters light".split())
    assert vc.voice_missing_lines([{"n": 1, "text": line}], heard) == []
