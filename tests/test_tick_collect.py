"""The chain's own clock also starts a collection, so a finished reel does not wait on GitHub's cron.

main 2026-12-12 (pk: "Make it automatic so you don't have to do anything"): on 2026-12-12 the collector's
twenty-minute cron did not fire for six hours while a finished Kaggle reel sat uncollected.
"""
import datetime
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

import chain_tick

NOW = datetime.datetime(2026, 12, 12, 9, 0, tzinfo=datetime.timezone.utc)


def _run(minutes_ago, status='completed'):
    at = (NOW - datetime.timedelta(minutes=minutes_ago)).strftime('%Y-%m-%dT%H:%M:%SZ')
    return {'databaseId': 1, 'status': status, 'createdAt': at}


def test_a_stale_collector_lets_the_clock_collect():
    assert chain_tick.collect_due([_run(360)], NOW) is True


def test_a_recent_collection_is_left_alone():
    assert chain_tick.collect_due([_run(10)], NOW) is False


def test_a_live_collection_is_never_doubled():
    assert chain_tick.collect_due([_run(360, status='in_progress')], NOW) is False
    assert chain_tick.collect_due([_run(5, status='queued')], NOW) is False


def test_an_unreadable_list_does_not_guess():
    """The collector's cron is still the second path; the clock does not invent a collection on a failed read."""
    assert chain_tick.collect_due(None, NOW) is False


def test_no_collection_ever_recorded_starts_one():
    assert chain_tick.collect_due([], NOW) is True


def test_the_interval_is_thirty_minutes():
    assert chain_tick.COLLECT_EVERY_MIN == 30
    assert chain_tick.collect_due([_run(29)], NOW) is False
    assert chain_tick.collect_due([_run(31)], NOW) is True


def test_the_tick_job_collects_before_it_sleeps():
    """A tick sleeps for hours, so collection cannot wait for the act step at the end of it."""
    wf = (ROOT / '.github/workflows/khabar-brain-tick.yml').read_text(encoding='utf-8')
    assert 'chain_tick.py collect' in wf
    assert wf.index('chain_tick.py collect') < wf.index('chain_tick.py sleep')


def test_the_tick_arms_its_successor_before_it_sleeps():
    """A tick killed at the six-hour job limit never reaches its end, so the successor cannot wait for it."""
    wf = (ROOT / '.github/workflows/khabar-brain-tick.yml').read_text(encoding='utf-8')
    assert 'chain_tick.py arm-successor' in wf
    assert wf.index('chain_tick.py arm-successor') < wf.index('chain_tick.py sleep')


def test_arming_at_the_start_still_refuses_a_second_clock():
    """The 2026-12-11 incident: arming on start spawned 21 ticks. needs_arm is what prevents a repeat."""
    assert chain_tick.needs_arm([{'databaseId': 2, 'status': 'in_progress'}], 1) is False
    assert chain_tick.needs_arm([{'databaseId': 1, 'status': 'in_progress'}], 1) is True
