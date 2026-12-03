import datetime
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
import meta_post as m

DISC = 'AI voiceover • fictional dialogue'
NOW = datetime.datetime(2026, 12, 3, 4, 0, tzinfo=datetime.timezone.utc)


def caption(hook='A lake that disappears every year.', tags='#khabarminute #facts #nepal'):
    return hook + '\n' + DISC + '\n' + tags


class CaptionT(unittest.TestCase):
    def test_short_caption_unchanged(self):
        c = caption()
        self.assertEqual(m.threads_caption(c, DISC), c)

    def test_long_caption_fits_budget_and_keeps_disclosure(self):
        hook = 'A lake that disappears every single year and comes back on its own, ' * 20
        c = caption(hook.strip())
        out = m.threads_caption(c, DISC)
        self.assertLessEqual(len(out.encode('utf-8')), 500)
        self.assertIn(DISC, out)   # the disclosure is never trimmed away

    def test_tags_survive_when_the_hook_leaves_room(self):
        hook = 'A lake that disappears every single year and comes back on its own, ' * 4
        out = m.threads_caption(caption(hook.strip()), DISC)
        self.assertLessEqual(len(out.encode('utf-8')), 500)
        self.assertIn(DISC, out)
        self.assertIn('#khabarminute', out)

    def test_never_cuts_mid_word(self):
        hook = 'pneumonoultramicroscopicsilicovolcanoconiosis ' * 12
        out = m.threads_caption(caption(hook.strip()), DISC)
        self.assertNotRegex(out, r'\bpneumonoultramicroscopicsilicovolcan\w* \n')
        for word in out.replace('\n', ' ').split():
            self.assertTrue(word.startswith('#') or word in hook or word in DISC or len(word) < len('pneumono') or word == hook.split()[0],
                            'cut word: ' + word)

    def test_impossible_budget_refuses(self):
        with self.assertRaises(m.MetaError):
            m.threads_caption('x ' * 400, 'D' * 600)


class IdentityT(unittest.TestCase):
    def fake(self, responses):
        def _req(url, token='', data=None, params=None, headers=None):
            for key, val in responses:
                if key in url:
                    return val
            raise AssertionError('unexpected url ' + url)
        return _req

    def test_instagram_identity_ok_and_mismatch(self):
        ok = self.fake([('/me', {'user_id': m.IG_ACCOUNT_ID, 'username': 'khabarminutenepal'})])
        with mock.patch.object(m, 'request', ok):
            self.assertEqual(m.identity('instagram', 't'), (m.IG_ACCOUNT_ID, 'khabarminutenepal'))
        bad = self.fake([('/me', {'user_id': '999', 'username': 'someoneelse'})])
        with mock.patch.object(m, 'request', bad):
            with self.assertRaises(m.MetaError):
                m.identity('instagram', 't')

    def test_threads_identity_needs_id_and_username(self):
        with mock.patch.object(m, 'request', self.fake([('/me', {'id': m.THREADS_USER_ID, 'username': 'khabarminutenepal'})])):
            self.assertEqual(m.identity('threads', 't')[0], m.THREADS_USER_ID)
        with mock.patch.object(m, 'request', self.fake([('/me', {'id': m.THREADS_USER_ID, 'username': 'other'})])):
            with self.assertRaises(m.MetaError):
                m.identity('threads', 't')

    def test_facebook_page_must_match(self):
        with mock.patch.object(m, 'request', self.fake([('/me', {'id': m.FB_PAGE_ID, 'name': 'Khabar Minute'})])):
            self.assertEqual(m.identity('facebook', 't'), (m.FB_PAGE_ID, 'Khabar Minute'))
        with mock.patch.object(m, 'request', self.fake([('/me', {'id': '42', 'name': 'Other Page'})])):
            with self.assertRaises(m.MetaError):
                m.identity('facebook', 't')


class LedgerT(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.old = m.LEDGER
        m.LEDGER = os.path.join(self.dir, 'meta_ledger.json')
        self.patches = [mock.patch.object(m, 'commit_ledger', lambda msg: True)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        m.LEDGER = self.old

    def seed(self, entries):
        json.dump({'posts': entries}, open(m.LEDGER, 'w'))

    def test_posts_today_counts_attempting_and_accepted_only(self):
        day = NOW.astimezone(m.TZ).date().isoformat()
        self.seed([
            {'source_run': '1', 'network': 'instagram', 'at': day + 'T01:00', 'state': 'accepted'},
            {'source_run': '2', 'network': 'instagram', 'at': day + 'T02:00', 'state': 'attempting'},
            {'source_run': '3', 'network': 'instagram', 'at': day + 'T03:00', 'state': 'failed'},
            {'source_run': '4', 'network': 'threads', 'at': day + 'T04:00', 'state': 'accepted'},
        ])
        self.assertEqual(len(m.posts_today(m.load_ledger(), 'instagram', NOW)), 2)
        self.assertEqual(len(m.posts_today(m.load_ledger(), 'threads', NOW)), 1)

    def test_missing_token_skips_without_failing(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertTrue(m.post_network('99', 'instagram', 'https://x/y.mp4', caption(), DISC, 3, NOW))

    def test_accepted_is_never_reposted(self):
        self.seed([{'source_run': '9', 'network': 'instagram', 'state': 'accepted', 'post_id': 'p1',
                    'at': NOW.astimezone(m.TZ).isoformat()}])
        env = {'IG_TOKEN': 'tok'}
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch.object(m, 'request', lambda *a, **k: (_ for _ in ()).throw(AssertionError('no network allowed'))):
            self.assertTrue(m.post_network('9', 'instagram', 'https://x/y.mp4', caption(), DISC, 3, NOW))

    def test_unconfirmed_attempt_blocks_blind_retry(self):
        self.seed([{'source_run': '9', 'network': 'instagram', 'state': 'attempting', 'container_id': 'c1',
                    'at': NOW.astimezone(m.TZ).isoformat()}])
        with mock.patch.dict(os.environ, {'IG_TOKEN': 'tok'}, clear=True):
            self.assertFalse(m.post_network('9', 'instagram', 'https://x/y.mp4', caption(), DISC, 3, NOW))

    def test_daily_cap_blocks(self):
        day = NOW.astimezone(m.TZ).date().isoformat()
        self.seed([{'source_run': str(i), 'network': 'threads', 'at': day + 'T0%d:00' % i, 'state': 'accepted'}
                   for i in range(3)])
        with mock.patch.dict(os.environ, {'THREADS_TOKEN': 'tok'}, clear=True):
            self.assertFalse(m.post_network('77', 'threads', 'https://x/y.mp4', caption(), DISC, 3, NOW))

    def test_attempt_is_recorded_before_any_create_call(self):
        order = []
        real_record = m.record

        def spy_record(run, network, state, msg, **fields):
            order.append(('record', state, fields.get('container_id')))
            return real_record(run, network, state, msg, **fields)

        def fake_request(url, token='', data=None, params=None, headers=None):
            if url.endswith('/media_publish'):
                order.append(('publish',))
                return {'id': 'p100'}
            if url.endswith('/me'):
                return {'user_id': m.IG_ACCOUNT_ID, 'username': 'khabarminutenepal'}
            if url.endswith('/media'):
                order.append(('create',))
                return {'id': 'c100'}
            if 'c100' in url and data is None:
                return {'status_code': 'FINISHED'}
            raise AssertionError('unexpected ' + url)

        with mock.patch.dict(os.environ, {'IG_TOKEN': 'tok'}, clear=True), \
             mock.patch.object(m, 'record', spy_record), \
             mock.patch.object(m, 'request', fake_request), \
             mock.patch.object(m.time, 'sleep', lambda s: None):
            self.assertTrue(m.post_network('5', 'instagram', 'https://x/y.mp4', caption(), DISC, 3, NOW))
        kinds = [o[0] for o in order]
        self.assertEqual(kinds, ['record', 'create', 'record', 'publish', 'record'])
        self.assertEqual(order[0], ('record', 'attempting', None))  # attempt committed BEFORE the container create
        entry = m.find(m.load_ledger(), '5', 'instagram')
        self.assertEqual(entry['state'], 'accepted')
        self.assertEqual(entry['post_id'], 'p100')


class SubmitT(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.old = m.LEDGER
        m.LEDGER = os.path.join(self.dir, 'meta_ledger.json')
        self.p = mock.patch.object(m, 'commit_ledger', lambda msg: True)
        self.p.start()

    def tearDown(self):
        self.p.stop()
        m.LEDGER = self.old

    def test_facebook_rejects_unknown_upload_host(self):
        calls = []

        def fake_request(url, token='', data=None, params=None, headers=None):
            calls.append(url)
            if 'video_reels' in url:
                return {'video_id': 'v1', 'upload_url': 'https://evil.example.com/upload'}
            raise AssertionError(url)

        with mock.patch.object(m, 'request', fake_request):
            with self.assertRaises(m.MetaError):
                m.submit('5', 'facebook', 'tok', m.FB_PAGE_ID, caption(), 'https://x/y.mp4')
        self.assertEqual(len(calls), 1)  # only the start call; credentials never reached the bad host

    def test_container_error_is_not_retried(self):
        def fake_request(url, token='', data=None, params=None, headers=None):
            return {'status': 'ERROR'}
        with mock.patch.object(m, 'request', fake_request), mock.patch.object(m.time, 'sleep', lambda s: None):
            with self.assertRaises(m.MetaError):
                m.wait_container(m.TH, 'c9', 'tok', 'status')


if __name__ == '__main__':
    unittest.main()
