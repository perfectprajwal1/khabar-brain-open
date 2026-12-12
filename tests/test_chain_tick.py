import datetime, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import chain_tick

UTC = datetime.timezone.utc
NPT = datetime.timezone(datetime.timedelta(hours=5, minutes=45))
SLOTS = ['07:30', '16:00', '20:00']


def at(hhmm, day=11, tz=NPT):
    h, m = (int(x) for x in hhmm.split(':'))
    return datetime.datetime(2026, 12, day, h, m, tzinfo=tz).astimezone(UTC)


def utc(s):
    return datetime.datetime.strptime(s, '%Y-%m-%dT%H:%M').replace(tzinfo=UTC)


class NextTargetTests(unittest.TestCase):
    def test_the_next_slot_is_the_one_still_reachable(self):
        # 06:00 NPT: the 07:30 lead (04:30) has passed, so the next build is for 16:00, three hours before it
        self.assertEqual(chain_tick.next_target(at('06:00'), SLOTS, holds=[]), at('13:00'))

    def test_the_overnight_slot_is_targeted_the_evening_before(self):
        # 22:00 NPT (16:15Z): the next slot is tomorrow 07:30 NPT (01:45Z), so the build starts 04:30 NPT (22:45Z)
        self.assertEqual(chain_tick.next_target(at('22:00'), SLOTS), utc('2026-12-11T22:45'))

    def test_a_target_is_never_in_the_past(self):
        for hhmm in ['00:01', '04:29', '04:31', '12:59', '13:01', '16:59', '17:01', '23:59']:
            now = at(hhmm)
            assert chain_tick.next_target(now, SLOTS) > now, hhmm

    def test_the_lead_is_what_makes_a_build_land_before_its_slot(self):
        now = at('12:00')
        target = chain_tick.next_target(now, SLOTS, holds=[])
        self.assertEqual((at('16:00') - target).total_seconds(), chain_tick.LEAD_MIN * 60)


class PlanTests(unittest.TestCase):
    def test_a_short_gap_sleeps_then_builds(self):
        now = at('12:00')
        p = chain_tick.plan(now, now + datetime.timedelta(hours=4))
        self.assertEqual(p['action'], 'build')
        self.assertEqual(p['sleep'], 4 * 3600)

    def test_a_gap_longer_than_a_job_hands_the_target_on(self):
        now = at('12:00')
        p = chain_tick.plan(now, now + datetime.timedelta(hours=8, minutes=30))
        self.assertEqual(p['action'], 'hop')
        self.assertEqual(p['sleep'], chain_tick.MAX_SLEEP_MIN * 60)

    def test_a_passed_target_builds_at_once(self):
        now = at('12:00')
        p = chain_tick.plan(now, now - datetime.timedelta(minutes=5))
        self.assertEqual(p['action'], 'build')
        self.assertEqual(p['sleep'], 0)

    def test_every_gap_in_the_day_is_reachable_in_hops(self):
        # the three gaps: 8.5 h (07:30 -> 16:00), 4 h, and 11.5 h overnight
        for hours in (8.5, 4.0, 11.5):
            now = at('12:00')
            until = now + datetime.timedelta(hours=hours)
            hops, cursor = 0, now
            while True:
                p = chain_tick.plan(cursor, until)
                if p['action'] == 'build':
                    break
                hops += 1
                cursor = cursor + datetime.timedelta(seconds=p['sleep'])
                assert hops <= 3, 'a %.1f h gap took more than three jobs' % hours
            self.assertLessEqual(hops, 3, hours)

    def test_a_job_never_sleeps_past_the_six_hour_runner_limit(self):
        assert chain_tick.MAX_SLEEP_MIN * 60 < 6 * 3600


class ConfigTests(unittest.TestCase):
    def test_the_slots_come_from_the_post_config(self):
        # pk 2026-12-12 via main ("No time limit anytime can post"): the channel posts the moment a reel clears, so the
        # config carries no slots and the immediate switch instead. The old fixed-slot reading is gone on purpose.
        import json
        cfg = json.loads((ROOT / 'assets/auto_post.json').read_text())
        self.assertEqual(cfg.get('post_mode'), 'immediate')
        self.assertEqual(cfg['post_slots'], [])
        self.assertEqual(cfg['max_posts_per_day'], 4)


if __name__ == '__main__':
    unittest.main()
