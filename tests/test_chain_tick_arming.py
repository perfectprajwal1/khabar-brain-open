"""The clock holds exactly one tick, and arms the next one when it acts (main 2026-12-11).

Two failures are held here.

The first: the clock armed its next tick only after the sleep, so a tick cancelled by hand or killed while it
slept left nothing behind and the chain waited for the watchdog cron, which GitHub delivers hours apart.

The second, and the reason this file was rewritten the same day: the fix for the first armed a tick on start
and counted only runs newer than itself as successors. Every freshly started tick is the newest run in the
list, so each one armed another and the clock spawned 21 ticks in five minutes. Arming now happens once, when
the tick acts, and any other live tick is a reason not to arm.
"""
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import chain_tick  # noqa: E402

UTC = datetime.timezone.utc
SLOTS = ['07:30', '16:00', '20:00']
SELF = 48734806445
WF = Path(__file__).resolve().parents[1] / '.github' / 'workflows' / 'khabar-brain-tick.yml'


def _at(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))


def _run(rid, status):
    return {'databaseId': rid, 'status': status}


def test_the_successor_is_the_slot_after_the_one_being_aimed_at(monkeypatch):
    monkeypatch.setattr(chain_tick, '_holds', lambda: [])
    target = chain_tick.successor_target(_at('2026-12-11T22:45:00Z'), SLOTS)
    assert target == _at('2026-12-12T07:15:00Z')


def test_a_tick_aimed_at_a_held_slot_arms_the_next_open_one(monkeypatch):
    monkeypatch.setattr(chain_tick, '_holds', lambda: [_at('2026-12-11T14:15:00Z')])
    target = chain_tick.successor_target(_at('2026-12-11T10:15:00Z'), SLOTS)
    assert target == _at('2026-12-12T01:45:00Z') - datetime.timedelta(minutes=chain_tick.LEAD_MIN)


def test_a_tick_that_starts_while_another_is_sleeping_does_not_arm_a_second_one():
    # this is the runaway: the sleeper is older than me, and counting it as nothing let every tick arm another
    runs = [_run(SELF, 'in_progress'), _run(SELF - 900, 'in_progress')]
    assert not chain_tick.needs_arm(runs, SELF)


def test_a_queued_tick_counts_as_the_clock_being_held():
    assert not chain_tick.needs_arm([_run(SELF, 'in_progress'), _run(SELF + 7, 'queued')], SELF)


def test_this_tick_alone_does_not_block_its_own_arming():
    assert chain_tick.needs_arm([_run(SELF, 'in_progress')], SELF)


def test_finished_ticks_do_not_count():
    assert chain_tick.needs_arm([_run(SELF, 'in_progress'), _run(SELF - 7, 'completed')], SELF)


def test_an_unreadable_list_arms_anyway_because_a_spare_tick_beats_a_dead_clock():
    assert chain_tick.needs_arm(None, SELF)


def test_an_unknown_self_arms_only_when_nothing_is_alive():
    assert chain_tick.needs_arm([], '')
    assert not chain_tick.needs_arm([_run(SELF, 'in_progress')], '')


def test_ensure_successor_arms_the_next_slot_when_this_tick_is_alone(monkeypatch):
    monkeypatch.setattr(chain_tick, '_holds', lambda: [])
    sent = []
    monkeypatch.setattr(chain_tick, 'tick_runs', lambda limit=10: [_run(SELF, 'in_progress')])
    monkeypatch.setattr(chain_tick, 'dispatch_tick', lambda until: (sent.append(until), (True, ''))[1])
    assert chain_tick.ensure_successor(_at('2026-12-11T22:45:00Z'), self_id=SELF)
    # pk 2026-12-12 via main ("No time limit anytime can post"): there are no posting slots to arm a build for any more,
    # so the clock paces itself one hour ahead instead of aiming at a slot minus the lead.
    assert sent == [_at('2026-12-11T23:45:01Z')]


def test_ensure_successor_does_not_arm_while_another_tick_is_alive(monkeypatch):
    monkeypatch.setattr(chain_tick, '_holds', lambda: [])
    sent = []
    monkeypatch.setattr(chain_tick, 'tick_runs',
                        lambda limit=10: [_run(SELF, 'in_progress'), _run(SELF + 7, 'in_progress')])
    monkeypatch.setattr(chain_tick, 'dispatch_tick', lambda until: (sent.append(until), (True, ''))[1])
    assert chain_tick.ensure_successor(_at('2026-12-11T22:45:00Z'), self_id=SELF)
    assert sent == []


def test_the_hop_passes_a_datetime_to_the_dispatch(monkeypatch):
    # the hop hands its own target on so a sleep longer than one job can survive; it used to hand the raw CLI
    # string to a function that calls strftime, so every hop died and the failure net re-armed instead
    sent = []
    monkeypatch.setattr(chain_tick, 'dispatch_tick', lambda until: (sent.append(until), (True, ''))[1])
    assert chain_tick.cmd_act('hop', '2026-12-11T22:45:00Z') == 0
    assert sent == [_at('2026-12-11T22:45:00Z')]


def test_the_workflow_arms_one_successor_before_it_sleeps():
    """2026-12-12 (main): the tick restarts itself, so a tick killed at the six-hour job limit cannot stop the clock.

    This replaces the old guard "the workflow does not arm before it sleeps". That guard existed because arming on
    start spawned 21 ticks in five minutes on 2026-12-11 - and the cause was needs_arm comparing creation order
    instead of liveness, which live_others fixed. Arming before the sleep is now safe because needs_arm refuses
    whenever ANY other tick is queued or running; the test below pins that invariant, so the spawn cannot come back
    through this door.
    """
    text = WF.read_text()
    assert 'arm-successor' in text
    assert text.index('chain_tick.py arm-successor') < text.index('chain_tick.py sleep')
    assert text.index('chain_tick.py sleep') < text.index('chain_tick.py act')
    assert chain_tick.needs_arm([{'databaseId': 2, 'status': 'queued'}], 1) is False


def test_the_workflow_keeps_the_clock_alive_when_the_tick_did_not_act():
    text = WF.read_text()
    net = text[text.index('arm-next'):]
    assert 'if: always()' in net
    assert "steps.act.outcome != 'success'" in net


def test_the_workflow_serialises_ticks_so_two_can_never_act_at_once():
    text = WF.read_text()
    assert 'group: chain-clock' in text
    assert 'cancel-in-progress: false' in text
