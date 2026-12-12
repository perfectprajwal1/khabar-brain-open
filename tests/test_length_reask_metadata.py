"""The length ask returns wording, not metadata (run 48945005564: KeyError('emotion') right after the ask)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))

import length_reask as lr


def _old(n, text, emo='neutral', role='body', claims=None):
    return {'n': n, 'text': text, 'emotion': emo, 'role': role, 'claims': claims or ['c1']}


def test_extended_lines_keep_emotion_role_and_claims():
    old = [_old(1, 'हुक', 'confident', 'hook'), _old(2, 'शरीर', 'serious'), _old(3, 'अन्त्य', 'warm', 'takeaway')]
    new = [{'text': 'हुक नयाँ'}, {'text': 'शरीर नयाँ'}, {'text': 'अन्त्य नयाँ'}]  # the model returns wording only
    got = lr.carry_metadata(old, new)
    assert [l['n'] for l in got] == [1, 2, 3]
    assert [l['emotion'] for l in got] == ['confident', 'serious', 'warm']
    assert [l['role'] for l in got] == ['hook', 'body', 'takeaway']
    assert all(l['claims'] == ['c1'] for l in got)
    assert [l['text'] for l in got] == ['हुक नयाँ', 'शरीर नयाँ', 'अन्त्य नयाँ']  # the wording is the model's


def test_no_keyerror_after_carry():
    old = [_old(1, 'एक'), _old(2, 'दुई')]
    got = lr.carry_metadata(old, [{'text': 'एक'}, {'text': 'दुई'}])
    assert sum(len(l['text'].split()) for l in got) == 2
    for l in got:
        l['emotion']  # the exact access that raised KeyError('emotion') on run 48945005564
