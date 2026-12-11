"""The clock arms its next link before it sleeps, and never arms a second one (main 2026-12-11).

Before this, a tick armed the next one only after its sleep. A tick that was cancelled, lost its runner, or was
killed at the job limit therefore left nothing behind, and the chain waited for the watchdog cron, which GitHub
was delivering about once every 15 hours. These tests hold the two halves of the fix: the successor is armed
while the tick is still alive, and the arming is idempotent so one slot never gets two builds.
"""
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import chain_tick  # noqa: E402

UTC = datetime.timezone.utc
SLOTS = ['07:30', '16:00', '20:00']
SELF = 48734806445


def _at(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))


def _run(rid, status):
    return {'databaseId': rid, 'status': status}


def test_the_successor_is_the_slot_after_the_one_being_aimed_at(monkeypatch):
    monkeypatch.setattr(chain_tick, '_holds', lambda: [])
    # aimed at tomorrow 07:30 (01:45Z), so the successor is tomorrow 16:00 (10:15Z) minus the lead
    target = chain_tick.successor_target(_at('2026-12-11T22:45:00Z'), SLOTS)
    assert target == _at('2026-12-12T07:15:00Z')


def test_a_tick_aimed_at_a_held_slot_arms_the_next_open_one(monkeypatch):
    monkeypatch.setattr(chain_tick, '_holds', lambda: [_at('2026-12-11T14:15:00Z')])
    target = chain_tick.successor_target(_at('2026-12-11T10:15:00Z'), SLOTS)
    assert target == _at('2026-12-12T01:45:00Z') - datetime.timedelta(minutes=chain_tick.LEAD_MIN)


def test_an_older_live_tick_is_not_a_successor_and_does_not_stop_the_arming():
    # the previous tick is still running while it dispatches this one: it must not be mistaken for a successor
    runs = [_run(SELF - 900, 'in_progress')]
    assert chain_tick.needs_arm(runs, SELF)


def test_this_tick_alone_does_not_count_as_its_own_successor():
    assert chain_tick.needs_arm([_run(SELF, 'in_progress')], SELF)


def test_a_newer_live_tick_is_the_successor_so_nothing_is_armed():
    runs = [_run(SELF, 'in_progress'), _run(SELF + 7, 'queued')]
    assert not chain_tick.needs_arm(runs, SELF)


def test_a_newer_finished_tick_is_not_a_successor():
    runs = [_run(SELF + 7, 'completed')]
    assert chain_tick.needs_arm(runs, SELF)


def test_an_unreadable_list_arms_anyway_because_a_spare_tick_beats_a_dead_clock():
    assert chain_tick.needs_arm(None, SELF)


def test_ensure_successor_dispatches_before_the_sleep_can_die(monkeypatch):
    monkeypatch.setattr(chain_tick, '_holds', lambda: [])
    sent = []
    monkeypatch.setattr(chain_tick, 'tick_runs', lambda limit=10: [_run(SELF, 'in_progress')])
    monkeypatch.setattr(chain_tick, 'dispatch_tick', lambda until: (sent.append(until), (True, ''))[1])
    assert chain_tick.ensure_successor(_at('2026-12-11T22:45:00Z'), self_id=SELF)
    assert sent == [_at('2026-12-12T07:15:00Z')]


def test_ensure_successor_does_not_arm_a_second_tick_for_the_same_clock(monkeypatch):
    monkeypatch.setattr(chain_tick, '_holds', lambda: [])
    sent = []
    monkeypatch.setattr(chain_tick, 'tick_runs',
                        lambda limit=10: [_run(SELF, 'in_progress'), _run(SELF + 7, 'queued')])
    monkeypatch.setattr(chain_tick, 'dispatch_tick', lambda until: (sent.append(until), (True, ''))[1])
    assert chain_tick.ensure_successor(_at('2026-12-11T22:45:00Z'), self_id=SELF)
    assert sent == []


def test_the_shipped_tick_workflow_arms_before_it_sleeps():
    text = (Path(__file__).resolve().parents[1] / '.github' / 'workflows' /
            'khabar-brain-tick.yml').read_text()
    arm = text.index('arm-successor')
    sleep = text.index('chain_tick.py sleep')
    assert arm < sleep, 'the successor must be armed before the tick sleeps'
