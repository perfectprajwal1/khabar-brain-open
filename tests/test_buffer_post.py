from unittest import mock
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


class ScheduledMainT(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.dir, 'assets'))
        self.cwd = os.getcwd()
        os.chdir(self.dir)
        open('video.mp4', 'wb').write(b'\x00' * 64)
        open('cap.txt', 'w').write('hook\nAI voiceover • fictional dialogue\n#khabarminute')
        self.env = mock.patch.dict(os.environ, {
            'BUFFER_API_KEY': 'k', 'VIDEO': 'video.mp4', 'VIDEO_URL': 'https://x/y.mp4',
            'SOURCE_RUN': '555', 'CAPTION_FILE': 'cap.txt'}, clear=True)
        self.env.start()
        self.gql_calls = []

    def tearDown(self):
        self.env.stop()
        os.chdir(self.cwd)

    def write_cfg(self, cfg):
        import json as j
        j.dump(cfg, open('assets/auto_post.json', 'w'))
        j.dump({'posts': []}, open('assets/posted_ledger.json', 'w'))

    def fake_gql(self, key, query, variables=None):
        self.gql_calls.append(query)
        if 'organizations' in query:
            return {'data': {'account': {'organizations': [{'id': 'o1'}]}}}
        if 'channels' in query:
            return {'data': {'channels': [{'id': 'c1', 'service': 'tiktok'}]}}
        return {'data': {'createPost': {'post': {'id': 'p9', 'status': 'scheduled'}}}}

    def test_acceptance_is_recorded_scheduled_not_posted(self):
        import json as j
        self.write_cfg({'enabled': True, 'max_posts_per_day': 3, 'caption': 'AI voiceover • fictional dialogue',
                        'ai_label': 'off', 'channels': ['tiktok'], 'post_slots': ['07:30', '16:00', '20:00']})
        with mock.patch.object(b, 'check_url', lambda u, v: ''), \
             mock.patch.object(b, 'gql', self.fake_gql), \
             mock.patch.object(b, 'commit_ledger', lambda m: True):
            self.assertEqual(b.main(), 0)
        entry = j.load(open('assets/posted_ledger.json'))['posts'][0]
        self.assertEqual(entry['status'], 'scheduled')
        due = entry['scheduled_for']
        self.assertTrue(due.endswith('.000Z'))
        import datetime
        self.assertGreater(datetime.datetime.fromisoformat(due.replace('Z', '+00:00')),
                           datetime.datetime.now(datetime.timezone.utc))

    def test_missing_slots_refuses_before_any_network(self):
        import json as j
        self.write_cfg({'enabled': True, 'max_posts_per_day': 3, 'caption': 'AI voiceover • fictional dialogue',
                        'ai_label': 'off', 'channels': ['tiktok']})
        with mock.patch.object(b, 'check_url', lambda u, v: ''), \
             mock.patch.object(b, 'gql', self.fake_gql), \
             mock.patch.object(b, 'commit_ledger', lambda m: True):
            self.assertEqual(b.main(), 1)
        self.assertEqual(j.load(open('assets/posted_ledger.json'))['posts'], [])  # nothing recorded, nothing sent


def test_dropped_top_run_is_never_collected(tmp_path):
    import json
    for jid, meta in [('100', {'top_run': '11', 'mode': 'push', 'reel': False}),
                      ('200', {'top_run': '12', 'mode': 'push', 'reel': False})]:
        d = tmp_path / jid
        d.mkdir()
        (d / 'join-meta.json').write_text(json.dumps(meta))
    drops = tmp_path / 'drops.json'
    drops.write_text(json.dumps({'top_runs': ['11']}))
    # 11 is older and pending but dropped: the collector takes 12
    assert pk.pending(str(tmp_path), str(drops)) == ['12']
    # without a drops file the order is unchanged
    assert pk.pending(str(tmp_path)) == ['11', '12']
    # a missing or broken drops file drops nothing
    assert pk.pending(str(tmp_path), str(tmp_path / 'nope.json')) == ['11', '12']
