"""pk 2026-12-04 GLM audit fix (relayed by main): gate-blocked topics cool down after 14 days
instead of excluding forever. Entries are never deleted; legacy entries start their cooldown
on first run."""
import sys, unittest, datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import blocked_topics


class Cooldown(unittest.TestCase):
    def test_legacy_entries_blocked_today(self):
        h = {'gate_blocked_topics': ['bones', 'crow']}
        self.assertEqual(sorted(blocked_topics.active_blocked(h, today=datetime.date(2026, 12, 4))), ['bones', 'crow'])
        self.assertEqual(h['gate_blocked_since']['bones'], '2026-12-04')  # seeded in place

    def test_expired_topic_returns_to_the_pool(self):
        h = {'gate_blocked_topics': ['bones'],
             'gate_blocked_since': {'bones': '2026-11-15'}}  # 19 days ago
        self.assertEqual(blocked_topics.active_blocked(h, today=datetime.date(2026, 12, 4)), [])

    def test_inside_cooldown_still_blocked(self):
        h = {'gate_blocked_topics': ['bones'],
             'gate_blocked_since': {'bones': '2026-12-01'}}
        self.assertEqual(blocked_topics.active_blocked(h, today=datetime.date(2026, 12, 4)), ['bones'])

    def test_nothing_deleted(self):
        h = {'gate_blocked_topics': ['bones'],
             'gate_blocked_since': {'bones': '2026-11-15'}}
        blocked_topics.active_blocked(h, today=datetime.date(2026, 12, 4))
        self.assertEqual(h['gate_blocked_topics'], ['bones'])  # pk's hard limit: never delete


if __name__ == '__main__':
    unittest.main()
