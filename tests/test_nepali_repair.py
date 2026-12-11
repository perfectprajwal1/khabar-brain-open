"""Bounded register repair: only dirty lines move, digits and claim ids never do, and dirty fails closed."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import nepali_repair  # noqa: E402
import talking_pass_ne as tp  # noqa: E402

LINES = [
    {'n': 1, 'text': 'के समुद्रभित्र पनि ताल हुन्छन्?', 'claims': ['c1']},
    {'n': 2, 'text': 'गल्फ अफ मेक्सिकोका ब्राइन पुल र अन्य ब्राइन तालहरू, गल्फ सुकेको बेला जम्मा भएका नुनका ढिक्काहरू पग्लिएर बनेका हुन्, जुन कुरा निकै अचम्मको छ।', 'claims': ['c1']},
    {'n': 3, 'text': 'तर यति मात्रै होइन नि।', 'claims': []},
    {'n': 4, 'text': 'समुद्री पानी र ब्राइन पुलको बीचमा हामीले ह्यालोक्लाइन देख्छौँ, जुन घनत्वका तहहरू छुट्याउने एउटा प्रस्ट देखिने सिमाना हो।', 'claims': ['c3']},
]


def test_clean_lines_are_left_alone():
    fixed, report = nepali_repair.repair_lines([LINES[0], LINES[2]])
    assert [l['text'] for l in fixed] == [LINES[0]['text'], LINES[2]['text']]
    assert report['changed'] == 0


def test_long_lines_are_split_to_zero_hits():
    fixed, report = nepali_repair.repair_lines(LINES)
    assert report['dirty'] == []
    for line in fixed:
        assert tp.blocking_hits(line['text'], keep_digits=True) == []
    assert report['changed'] == 2


def test_claims_and_digits_survive():
    fixed, _ = nepali_repair.repair_lines(LINES)
    assert [l['claims'] for l in fixed] == [l['claims'] for l in LINES]
    assert [tp.digits(l['text']) for l in fixed] == [tp.digits(l['text']) for l in LINES]


def test_a_line_that_cannot_be_repaired_stays_dirty():
    # a written register shape is not something deterministic surgery can remove
    text = 'उक्त कुरा भएको छ।'
    _, report = nepali_repair.repair_lines([{'n': 9, 'text': text, 'claims': []}])
    assert report['dirty'], 'an unrepaired written shape must be reported dirty, not quietly shipped'
