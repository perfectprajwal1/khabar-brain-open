"""Unblocking on today's verification, and the automatic re-block for a fact on probation."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import blocked_topics as bt  # noqa: E402


def _hist():
    return {'gate_blocked_topics': ['a', 'b'], 'gate_blocked_since': {'a': '2026-12-05', 'b': '2026-12-05'}}


def test_only_a_verified_fact_comes_back_and_the_record_says_why():
    h = _hist()
    verif = {'a': {'approved': True, 'checked_at': '2026-12-11T07:00Z', 'pages': {'u': {'status': 'ok'}}},
             'b': {'approved': False, 'errors': ['page not fetched']}}
    done = bt.unblock_with_verification(h, ['a', 'b'], verif, today=__import__('datetime').date(2026, 12, 11))
    assert done == ['a']
    assert 'a' not in h['gate_blocked_topics'] and 'b' in h['gate_blocked_topics']
    assert h['gate_unblocked']['a']['probation'] is True
    assert h['gate_blocked_record']['a']['reason'].startswith('verify_facts approved today')


def test_a_still_failing_fact_keeps_todays_specific_reason():
    h = _hist()
    bt.keep_blocked(h, {'b': 'page not fetched with real text'}, today=__import__('datetime').date(2026, 12, 11))
    assert h['gate_blocked_since']['b'] == '2026-12-11'
    assert 'page not fetched' in h['gate_blocked_record']['b']['reason']


def test_an_unblocked_fact_is_skipped_by_the_cooldown():
    import datetime
    h = _hist()
    bt.unblock_with_verification(h, ['a'], {'a': {'approved': True}}, today=datetime.date(2026, 12, 11))
    active = bt.active_blocked(h, today=datetime.date(2026, 12, 11))
    assert 'a' not in active and 'b' in active


def test_one_failure_puts_a_probation_fact_back_on_the_block(tmp_path):
    import datetime
    p = tmp_path / 'used_history.json'
    h = _hist()
    bt.unblock_with_verification(h, ['a'], {'a': {'approved': True}}, today=datetime.date(2026, 12, 11))
    p.write_text(json.dumps(h))
    assert bt.reblock_on_failure('a', 'write:M02:word band', history_path=p) is True
    after = json.loads(p.read_text())
    assert 'a' in after['gate_blocked_topics'] and 'a' not in after['gate_unblocked']
    assert 'probation' in after['gate_blocked_record']['a']['reason']


def test_a_fact_that_was_never_on_probation_is_left_alone(tmp_path):
    p = tmp_path / 'used_history.json'
    p.write_text(json.dumps(_hist()))
    assert bt.reblock_on_failure('b', 'write:M02:x', history_path=p) is False
    assert json.loads(p.read_text())['gate_blocked_topics'] == ['a', 'b']
