"""pk 2026-12-10 via main: the hook phrase is never spoken a second time verbatim.

Run 48417566900 (wood frog) built a 33 s voice and then hard-failed at the timeline step:
  line 1 'Wood frogs utilize a cryogenic freezing process.'
  line 2 'Now, Wood frogs utilize a cryogenic freezing process during hibernation.'
The opening word-by-word pop needs exactly one exact aligned-word match, so the restatement cost
the run a render. The composer already refuses such a candidate; the writer and humanizer stages
now see the same rule while they still have calls to repair it, and it fails closed otherwise.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import readability

FROG = [
    'Wood frogs utilize a cryogenic freezing process.',
    'Now, Wood frogs utilize a cryogenic freezing process during hibernation.',
    "But that's not the full story.",
    "During the freeze the frog's breathing, blood flow, and heart beat cease.",
    'What should we explain next? Comment below.',
]

CLEAN = [
    'Seafloor stripes record magnetic flips.',
    'New crust forms at mid-ocean ridges and moves away from the ridge.',
    'A magnetometer towed behind a ship reads the stripes.',
    'What should we explain next? Comment below.',
]


def _lines(texts):
    return [{'n': i + 1, 'text': t} for i, t in enumerate(texts)]


def test_the_wood_frog_script_is_rejected():
    errs = readability.hook_repeat_errors(_lines(FROG))
    assert errs and 'repeats the hook phrase' in errs[0]
    assert errs[0].startswith('line 2')


def test_line_errors_carries_the_rule_to_every_stage():
    assert any('repeats the hook phrase' in e for e in readability.line_errors(_lines(FROG)))


def test_a_clean_script_passes():
    assert readability.hook_repeat_errors(_lines(CLEAN)) == []
    assert readability.line_errors(_lines(CLEAN)) == []


def test_case_punctuation_and_a_leading_connector_do_not_hide_a_repeat():
    lines = _lines(['Sharks detect electricity with face pores.',
                    'So sharks detect electricity with face pores, and they use it to hunt.'])
    assert readability.hook_repeat_errors(lines)


def test_a_short_hook_is_not_checked():
    lines = _lines(['Venus is hot.', 'Venus is hot enough to melt lead.'])
    assert readability.hook_repeat_errors(lines) == []


def test_a_question_hook_that_is_answered_is_fine():
    lines = _lines(['What is a magnetometer for?', 'It reads the magnetic field of the seafloor.'])
    assert readability.hook_repeat_errors(lines) == []


def test_one_line_has_nothing_to_repeat():
    assert readability.hook_repeat_errors(_lines(['Wood frogs freeze solid.'])) == []
    assert readability.hook_repeat_errors([]) == []
