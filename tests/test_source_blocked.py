"""GLM whole-repo audit 2026-12-05, fix 8: a fact whose source fetch keeps raising cools
down for 14 days after 2 consecutive failures instead of burning a failed evidence check
every run. Entries are never deleted; a recovered fact keeps its history."""
import sys, unittest, datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import source_blocked

TODAY = datetime.date(2026, 12, 5)


class SourceBlocked(unittest.TestCase):
    def test_first_failure_does_not_exclude(self):
        h = {}
        source_blocked.record_fetch_failure(h, 'venus-metal-snow', today=TODAY)
        self.assertEqual(source_blocked.active_excluded(h, today=TODAY), [])

    def test_second_failure_excludes_for_cooldown(self):
        h = {}
        source_blocked.record_fetch_failure(h, 'venus-metal-snow', today=TODAY)
        source_blocked.record_fetch_failure(h, 'venus-metal-snow', today=TODAY)
        self.assertEqual(source_blocked.active_excluded(h, today=TODAY), ['venus-metal-snow'])
        self.assertEqual(source_blocked.active_excluded(h, today=TODAY + datetime.timedelta(days=13)), ['venus-metal-snow'])
        self.assertEqual(source_blocked.active_excluded(h, today=TODAY + datetime.timedelta(days=14)), [])

    def test_clear_resets_but_never_deletes(self):
        h = {}
        source_blocked.record_fetch_failure(h, 'venus-metal-snow', today=TODAY)
        source_blocked.record_fetch_failure(h, 'venus-metal-snow', today=TODAY)
        source_blocked.clear(h, 'venus-metal-snow', today=TODAY)
        self.assertEqual(source_blocked.active_excluded(h, today=TODAY), [])
        self.assertIn('venus-metal-snow', h['source_blocked_since'])  # pk's hard limit: never delete
        self.assertEqual(h['source_blocked_since']['venus-metal-snow']['failures'], 0)

    def test_clear_unknown_fact_is_a_noop(self):
        h = {}
        source_blocked.clear(h, 'never-seen')
        self.assertEqual(h, {})


if __name__ == '__main__':
    unittest.main()
