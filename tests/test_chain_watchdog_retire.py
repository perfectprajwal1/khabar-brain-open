"""The watchdog's retirement rule and the sweep itself.

Both exist because the safety net was dead for a day and said it was green: main() read `ledger` a few lines
before assigning it, so every sweep raised UnboundLocalError at the NOTHING BOOKED check, and the workflow's
`| tee` made that a successful run. Nothing retired the pending top 48704676929, and auto-start declined every
slot behind it.
"""
import datetime
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import chain_watchdog as w

ROOT = Path(__file__).resolve().parent.parent
TOP = '48704676929'


def minutes_ago(n):
    t = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=n)
    return t.isoformat(timespec='seconds')


def ev(run, top, mode='collect', produced=False, reel=False):
    return {'run': str(run), 'top_run': str(top), 'mode': mode, 'reel': reel, 'produced': produced}


# The three collects this top actually produced, all empty: 48780853831 (2026-12-11T12:16Z), 48905962109 and
# 48906056968 (both 2026-12-12T00:28Z, watchdog and collector). Each downloaded its own join-test artifact,
# found no top artifact, and left kaggle_out empty.
THREE_EMPTIES = [ev(48780853831, TOP), ev(48905962109, TOP), ev(48906056968, TOP)]


class EmptyCollectsTests(unittest.TestCase):
    def test_counts_only_this_tops_collects(self):
        e = [ev(1, '111'), ev(2, '111'), ev(3, '222'), ev(4, '111')]
        assert w.empty_collects('111', e) == 3

    def test_a_collect_that_produced_output_ends_the_run_of_empties(self):
        e = [ev(1, '111'), ev(2, '111'), ev(3, '111', produced=True), ev(4, '111')]
        assert w.empty_collects('111', e) == 1

    def test_a_reel_ends_the_run_of_empties(self):
        e = [ev(1, '111'), ev(2, '111', reel=True), ev(3, '111')]
        assert w.empty_collects('111', e) == 1

    def test_push_runs_are_not_collects(self):
        assert w.empty_collects('111', [ev(1, '111', mode='push'), ev(2, '111', mode='push')]) == 0

    def test_no_evidence_counts_nothing(self):
        assert w.empty_collects('111', []) == 0


class RetireDueTests(unittest.TestCase):
    def test_three_empty_collects_retire_a_session_older_than_a_kernel_can_run(self):
        # 48704676929 was created 2026-12-11T03:17:34Z; at 2026-12-12T00:35Z that is 21.3 h
        assert w.retire_due(TOP, minutes_ago(21.3 * 60), THREE_EMPTIES)

    def test_a_live_session_is_never_retired_early(self):
        # same three empties, but a session 3 h old can still be running on Kaggle
        assert not w.retire_due(TOP, minutes_ago(180), THREE_EMPTIES)

    def test_two_empties_are_not_enough(self):
        assert not w.retire_due(TOP, minutes_ago(21.3 * 60), THREE_EMPTIES[:2])

    def test_the_kernel_limit_is_the_floor(self):
        assert not w.retire_due(TOP, minutes_ago(w.KAGGLE_KERNEL_MAX_MIN - 5), THREE_EMPTIES)
        assert w.retire_due(TOP, minutes_ago(w.KAGGLE_KERNEL_MAX_MIN + 5), THREE_EMPTIES)

    def test_a_full_day_pending_is_retired_even_with_no_collect_evidence(self):
        # a dead top must never wedge the chain again, whatever the collects managed to do
        assert w.retire_due(TOP, minutes_ago(w.PENDING_ABSOLUTE_MAX_MIN + 5), [])

    def test_a_missing_timestamp_never_retires(self):
        assert not w.retire_due(TOP, None, THREE_EMPTIES)
        assert not w.retire_due(TOP, 'garbage', THREE_EMPTIES)

    def test_no_pending_top_never_retires(self):
        assert not w.retire_due(None, minutes_ago(600), THREE_EMPTIES)


class SweepRunsTests(unittest.TestCase):
    """The sweep must run to the end. On the code before this fix it raised UnboundLocalError here."""

    def _sweep(self, auto_on=True, posts=None):
        now = datetime.datetime.now(datetime.timezone.utc)
        tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: None)
        for sub in ('assets/facts', 'assets/research'):
            os.makedirs(os.path.join(tmp, sub), exist_ok=True)
        with open(os.path.join(tmp, 'assets', 'auto_post.json'), 'w') as f:
            json.dump({'enabled': auto_on, 'post_slots': []}, f)
        with open(os.path.join(tmp, 'assets', 'posted_ledger.json'), 'w') as f:
            json.dump({'posts': posts if posts is not None else
                       [{'status': 'posted', 'at': now.isoformat(timespec='seconds')}]}, f)
        fake_tick = mock.MagicMock()
        fake_tick.next_target.return_value = None
        fake_tick.dispatch_tick.return_value = (True, 'ok')
        cwd = os.getcwd()
        os.chdir(tmp)
        try:
            with mock.patch.object(w, 'STATUS', os.path.join(tmp, 'chain_status.json')), \
                    mock.patch.object(w, 'DROPS', os.path.join(tmp, 'dropped_joins.json')), \
                    mock.patch.object(w, 'gh', lambda *a: ''), \
                    mock.patch.object(w, 'pending_top', lambda: None), \
                    mock.patch.object(w, 'runs', lambda *a, **k: []), \
                    mock.patch.object(w, 'latest_funnel', lambda: {}), \
                    mock.patch.dict(sys.modules, {'chain_tick': fake_tick}):
                try:
                    w.main()
                    exited = None
                except SystemExit as exc:
                    exited = exc.code   # a blocking alert exits 1 after writing the status file
        finally:
            os.chdir(cwd)
        with open(os.path.join(tmp, 'chain_status.json')) as f:
            return json.load(f), exited

    def test_sweep_completes_with_auto_on_and_a_ledger(self):
        status, exited = self._sweep()
        assert exited is None
        assert status['posted_count'] == 1
        assert status['at']
        assert not [a for a in status['alerts'] if a.startswith('NOTHING BOOKED')]

    def test_sweep_still_flags_nothing_booked(self):
        status, exited = self._sweep(posts=[{'status': 'posted', 'at': minutes_ago(30 * 60)}])
        assert [a for a in status['alerts'] if a.startswith('NOTHING BOOKED')]
        assert exited == 1

    def test_a_refused_post_is_not_a_booking(self):
        status, exited = self._sweep(posts=[{'status': 'refused', 'at': minutes_ago(30)}])
        assert [a for a in status['alerts'] if a.startswith('NOTHING BOOKED')]
        assert exited == 1


class WorkflowTests(unittest.TestCase):
    """A green workflow must mean a green sweep."""

    def setUp(self):
        self.wf = (ROOT / '.github' / 'workflows' / 'khabar-brain-watchdog.yml').read_text()

    def test_the_sweep_step_fails_when_the_sweep_fails(self):
        sweep = self.wf.split('Watchdog sweep')[1].split('- name:')[0]
        assert 'set -o pipefail' in sweep, 'tee would hide a crashed sweep again'

    def test_state_is_still_committed_when_a_blocking_alert_exits_1(self):
        commit = self.wf.split('Commit chain status')[1]
        assert 'if: always()' in commit, 'a SELF-HEAL drop would never be pushed'


if __name__ == '__main__':
    unittest.main()
