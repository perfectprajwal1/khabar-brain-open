import datetime, sys, unittest, unittest.mock
from pathlib import Path
ROOT = Path('/tmp/kbo-main')
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'validator'))
UTC = datetime.timezone.utc


def mins_ago(n):
    return (datetime.datetime.now(UTC) - datetime.timedelta(minutes=n)).isoformat(timespec='seconds')


class WatchdogBlockingTests(unittest.TestCase):
    def test_a_chain_stopping_alert_is_blocking(self):
        import chain_watchdog as w
        self.assertTrue(w.blocking(['CLOCK RESTART FAILED: no tick was alive and the dispatch failed: x']))
        self.assertTrue(w.blocking(['DISPATCH FAILED: could not start the collect for pending top 1: x']))
        self.assertTrue(w.blocking(['SELF-HEAL: top run 1 dropped after 400 min pending']))
        self.assertTrue(w.blocking(['NOTHING BOOKED: no post booked in 24 h']))

    def test_a_recorded_but_harmless_alert_is_not_blocking(self):
        import chain_watchdog as w
        self.assertFalse(w.blocking(['DISPATCHED: collect for pending top 1.']))
        self.assertFalse(w.blocking(['CLOCK RESTARTED: no tick was alive, so one was dispatched']))

    def test_nothing_booked_is_true_only_when_the_ledger_is_old(self):
        import chain_watchdog as w
        now = datetime.datetime.now(UTC)
        fresh = [{'status': 'scheduled', 'at': mins_ago(60)}]
        stale = [{'status': 'scheduled', 'at': mins_ago(60 * 30)}]
        refused = [{'status': 'refused', 'at': mins_ago(10)}]
        self.assertFalse(w.nothing_booked(now, fresh))
        self.assertTrue(w.nothing_booked(now, stale))
        # a refused post is not a booked one
        self.assertTrue(w.nothing_booked(now, refused))


class TickGuardTests(unittest.TestCase):
    def test_an_armed_failure_is_not_a_green_run(self):
        # the build starts but the next slot was never armed: the clock is dead and the run must say so
        import chain_tick as t
        with unittest.mock.patch.object(t, 'dispatch_tick', lambda u: (False, 'boom')), \
             unittest.mock.patch.object(t, 'dispatch_build', lambda: (True, 'ok')):
            self.assertEqual(t.cmd_act('build', '2026-12-11T07:15:00Z'), 1)

    def test_a_slot_that_is_already_booked_is_not_built_again(self):
        import chain_tick as t
        until = datetime.datetime(2026, 12, 11, 7, 15, tzinfo=UTC)      # 13:00 NPT
        slot = '2026-12-11T10:15:00.000Z'                                # 16:00 NPT
        posts = [{'status': 'scheduled', 'scheduled_for': slot}]
        self.assertTrue(t.slot_covered(until, t.LEAD_MIN, posts))
        self.assertFalse(t.slot_covered(until, t.LEAD_MIN, [{'status': 'scheduled',
                                                             'scheduled_for': '2026-12-11T14:15:00.000Z'}]))
        self.assertFalse(t.slot_covered(until, t.LEAD_MIN, [{'status': 'failed', 'scheduled_for': slot}]))

    def test_a_booked_slot_does_not_start_a_build(self):
        import chain_tick as t
        until = datetime.datetime(2026, 12, 11, 7, 15, tzinfo=UTC)
        calls = []
        with unittest.mock.patch.object(t, 'dispatch_tick', lambda u: (calls.append('tick') or (True, 'ok'))), \
             unittest.mock.patch.object(t, 'dispatch_build', lambda: (calls.append('build') or (True, 'ok'))), \
             unittest.mock.patch.object(t, 'load_posts', lambda: [{'status': 'scheduled',
                                                                  'scheduled_for': '2026-12-11T10:15:00.000Z'}]):
            self.assertEqual(t.cmd_act('build', until.strftime('%Y-%m-%dT%H:%M:%SZ')), 0)
        self.assertNotIn('build', calls)


class FrozenApplyTests(unittest.TestCase):
    def test_a_line_count_mismatch_fails_closed(self):
        import frozen_lines_ne as fz
        en = [{'n': 1, 'text': 'a'}, {'n': 2, 'text': 'b'}]
        ne = [{'n': 1, 'text': 'क'}]
        with self.assertRaises(ValueError):
            fz.apply(en, ne)

if __name__ == '__main__':
    unittest.main()
