import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
import buffer_post as b
import pending_kaggle as pk
import buffer_gate as g


class T(unittest.TestCase):
    def test_one_tiktok_only(self):
        ch = [{'id': 'a', 'service': 'tiktok'}, {'id': 'b', 'service': 'youtube'}]
        self.assertEqual(b.pick_tiktok(ch), 'a')
        self.assertIsNone(b.pick_tiktok(ch + [{'id': 'c', 'service': 'tiktok'}]))
        self.assertIsNone(b.pick_tiktok([{'id': 'a', 'service': 'tiktok', 'isDisconnected': True}]))
        self.assertIsNone(b.pick_tiktok([{'id': 'a', 'service': 'tiktok', 'isLocked': True}]))

    def test_input_label_off_and_one_asset(self):
        i = b.build_input('c', 'cap', 'https://x/y.mp4')
        self.assertIs(i['metadata']['tiktok']['isAiGenerated'], False)
        self.assertIs(i['aiAssisted'], False)
        self.assertEqual(len(i['assets']), 1)
        self.assertEqual(i['schedulingType'], 'automatic')

    def test_url_must_be_https(self):
        self.assertIn('https', b.check_url('http://x/y.mp4', __file__))

    def test_pending_picks_only_unfinished(self):
        with tempfile.TemporaryDirectory() as d:
            def put(rid, top, reel, mode='push'):
                os.makedirs(os.path.join(d, str(rid)))
                json.dump({'top_run': str(top), 'mode': mode, 'reel': reel}, open(os.path.join(d, str(rid), 'join-meta.json'), 'w'))
            put(10, 1, False); put(11, 2, False); put(12, 2, True, 'collect')
            self.assertEqual(pk.pending(d), ['1'])

    def test_refused_does_not_use_the_cap(self):
        import datetime
        now = datetime.datetime(2026, 11, 30, 5, 0, tzinfo=datetime.timezone.utc)
        day = now.astimezone(g.TZ).date().isoformat()
        led = {'posts': [{'at': day + 'T01:00', 'status': 'refused'}, {'at': day + 'T02:00', 'status': 'attempting'}]}
        self.assertEqual(len(g.posts_today(led, now)), 1)


if __name__ == '__main__':
    unittest.main()
