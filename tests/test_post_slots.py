import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
import post_slots as ps
import buffer_post as b

UTC = datetime.timezone.utc
SLOTS = ['07:30', '16:00', '20:00']


def at_npt(day, h, m):
    return datetime.datetime(2026, 12, day, h, m, tzinfo=ps.TZ).astimezone(UTC)


class SlotT(unittest.TestCase):
    def test_morning_build_goes_to_4pm_slot(self):
        self.assertEqual(ps.iso(ps.next_slot(at_npt(3, 10, 0), SLOTS)), '2026-12-03T10:15:00.000Z')  # 16:00 NPT

    def test_afternoon_build_goes_to_8pm_slot(self):
        self.assertEqual(ps.iso(ps.next_slot(at_npt(3, 16, 30), SLOTS)), '2026-12-03T14:15:00.000Z')  # 20:00 NPT

    def test_after_last_slot_goes_to_next_morning(self):
        self.assertEqual(ps.iso(ps.next_slot(at_npt(3, 20, 30), SLOTS)), '2026-12-04T01:45:00.000Z')  # 07:30 NPT Dec 4
        self.assertEqual(ps.iso(ps.next_slot(at_npt(3, 23, 59), SLOTS)), '2026-12-04T01:45:00.000Z')

    def test_two_minute_grace_before_a_slot(self):
        # finishing at 19:59 NPT is too close for the 20:00 slot; take tomorrow morning
        self.assertEqual(ps.iso(ps.next_slot(at_npt(3, 19, 59), SLOTS)), '2026-12-04T01:45:00.000Z')
        # finishing at 19:57 NPT just makes 20:00
        self.assertEqual(ps.iso(ps.next_slot(at_npt(3, 19, 57), SLOTS)), '2026-12-03T14:15:00.000Z')

    def test_bad_and_empty_slots_mean_sharenow(self):
        self.assertIsNone(ps.next_slot(at_npt(3, 12, 0), []))
        self.assertIsNone(ps.next_slot(at_npt(3, 12, 0), None))
        self.assertIsNone(ps.next_slot(at_npt(3, 12, 0), ['junk', '25:99']))

    def test_unordered_config_is_sorted(self):
        self.assertEqual(ps.iso(ps.next_slot(at_npt(3, 10, 0), ['20:00', '07:30', '16:00'])), '2026-12-03T10:15:00.000Z')


class InputT(unittest.TestCase):
    def test_sharenow_unchanged_without_due(self):
        i = b.build_input('c', 'cap', 'https://x/y.mp4')
        self.assertEqual(i['mode'], 'shareNow')
        self.assertNotIn('dueAt', i)
        self.assertIs(i['metadata']['tiktok']['isAiGenerated'], False)

    def test_scheduled_input(self):
        due = datetime.datetime(2026, 12, 3, 14, 15, tzinfo=UTC)
        i = b.build_input('c', 'cap', 'https://x/y.mp4', due)
        self.assertEqual(i['mode'], 'customScheduled')
        self.assertEqual(i['dueAt'], '2026-12-03T14:15:00.000Z')
        self.assertEqual(i['schedulingType'], 'automatic')


if __name__ == '__main__':
    unittest.main()


class CollisionT(unittest.TestCase):
    def test_booked_slot_is_skipped(self):
        ledger = {'posts': [{'status': 'scheduled', 'scheduled_for': '2026-12-03T10:15:00.000Z'}]}
        due = ps.resolve_due({'post_slots': SLOTS}, ledger, at_npt(3, 10, 0))
        self.assertEqual(ps.iso(due), '2026-12-03T14:15:00.000Z')  # 16:00 taken -> 20:00

    def test_two_booked_slots_roll_to_next_day(self):
        ledger = {'posts': [{'status': 'scheduled', 'scheduled_for': '2026-12-03T10:15:00.000Z'},
                            {'status': 'scheduled', 'scheduled_for': '2026-12-03T14:15:00.000Z'}]}
        due = ps.resolve_due({'post_slots': SLOTS}, ledger, at_npt(3, 10, 0))
        self.assertEqual(ps.iso(due), '2026-12-04T01:45:00.000Z')  # 07:30 NPT Dec 4

    def test_refused_booking_frees_the_slot(self):
        ledger = {'posts': [{'status': 'refused', 'scheduled_for': '2026-12-03T10:15:00.000Z'}]}
        due = ps.resolve_due({'post_slots': SLOTS}, ledger, at_npt(3, 10, 0))
        self.assertEqual(ps.iso(due), '2026-12-03T10:15:00.000Z')

    def test_missing_or_invalid_config_fails_closed(self):
        for cfg in ({}, {'post_slots': []}, {'post_slots': ['junk']}, {'post_slots': None}):
            with self.assertRaises(ps.SlotError):
                ps.resolve_due(cfg, {'posts': []}, at_npt(3, 10, 0))

    def test_valid_config_still_resolves(self):
        due = ps.resolve_due({'post_slots': SLOTS}, {'posts': []}, at_npt(3, 10, 0))
        self.assertEqual(ps.iso(due), '2026-12-03T10:15:00.000Z')
