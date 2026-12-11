import datetime, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import chain_watchdog as w


def minutes_ago(n):
    t = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=n)
    return t.isoformat(timespec='seconds')


class DispatchDueTests(unittest.TestCase):
    def test_no_pending_top_never_dispatches(self):
        assert not w.dispatch_due(None, {}, [])

    def test_dispatches_when_a_top_run_is_pending(self):
        assert w.dispatch_due('48699595203', {}, [])

    def test_never_stacks_on_an_in_flight_join(self):
        # a queued or running collect already covers this top run
        assert not w.dispatch_due('48699595203', {}, ['in_progress'])

    def test_holds_off_for_the_same_top_run(self):
        d = {'top_run': '48699595203', 'at': minutes_ago(5)}
        assert not w.dispatch_due('48699595203', d, [])
        d = {'top_run': '48699595203', 'at': minutes_ago(w.COLLECT_EVERY_MIN + 1)}
        assert w.dispatch_due('48699595203', d, [])

    def test_a_new_top_run_dispatches_immediately(self):
        d = {'top_run': '48699595203', 'at': minutes_ago(1)}
        assert w.dispatch_due('48702279260', d, [])

    def test_unreadable_timestamp_does_not_block_forever(self):
        assert w.dispatch_due('48699595203', {'top_run': '48699595203', 'at': 'garbage'}, [])


class PendingExpiredTests(unittest.TestCase):
    def test_a_fresh_pending_run_is_not_expired(self):
        assert not w.pending_expired(minutes_ago(30))

    def test_a_session_with_nothing_after_hours_is_expired(self):
        assert w.pending_expired(minutes_ago(w.PENDING_MAX_MIN + 5))

    def test_a_missing_timestamp_never_expires(self):
        assert not w.pending_expired(None)
        assert not w.pending_expired('garbage')


if __name__ == '__main__':
    unittest.main()
