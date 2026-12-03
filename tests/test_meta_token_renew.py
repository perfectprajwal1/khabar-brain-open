import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
import meta_token_renew as r

KEY = {'key_id': 'k1', 'key': 'dummy-base64'}


class RenewT(unittest.TestCase):
    def router(self, calls):
        def _http(url, method='GET', token='', params=None, body=None, headers=None):
            calls.append((method, url))
            if '/actions/secrets/public-key' in url:
                return dict(KEY)
            if 'graph.instagram.com' in url and '/me' in url:
                return {'user_id': r.IG_ACCOUNT_ID, 'username': 'khabarminutenepal'}
            if 'graph.threads.com' in url and '/me' in url:
                return {'id': r.THREADS_USER_ID, 'username': 'khabarminutenepal'}
            if 'refresh_access_token' in url:
                return {'access_token': 'NEWTOKEN', 'expires_in': 5184000}
            raise AssertionError('unexpected call %s %s' % (method, url))
        return _http

    def env(self, **kw):
        base = {'META_SECRETS_PAT': 'pat', 'IG_TOKEN': 'oldig', 'THREADS_TOKEN': 'oldth'}
        base.update(kw)
        return mock.patch.dict(os.environ, base, clear=True)

    def test_preflight_refreshes_and_saves_nothing(self):
        calls = []
        with self.env(PREFLIGHT_ONLY='true'), mock.patch.object(r, 'http', self.router(calls)):
            self.assertEqual(r.main(), 0)
        self.assertFalse(any('refresh_access_token' in u for _, u in calls))
        self.assertFalse(any(mth == 'PUT' for mth, _ in calls))

    def test_scheduled_run_refreshes_and_saves_both_tokens(self):
        calls = []
        saved = []
        with self.env(PREFLIGHT_ONLY='false'), \
             mock.patch.object(r, 'http', self.router(calls)), \
             mock.patch.object(r, 'save_secret', lambda name, value, key: saved.append((name, value))), \
             mock.patch.object(r, 'notice', lambda lines: True):
            self.assertEqual(r.main(), 0)
        self.assertEqual(sorted(n for n, _ in saved), ['IG_TOKEN', 'THREADS_TOKEN'])
        self.assertTrue(all(v == 'NEWTOKEN' for _, v in saved))
        self.assertEqual(len([u for _, u in calls if 'refresh_access_token' in u]), 2)  # refreshed exactly once each

    def test_missing_pat_fails_closed(self):
        with mock.patch.dict(os.environ, {'IG_TOKEN': 'x', 'THREADS_TOKEN': 'y'}, clear=True):
            self.assertEqual(r.main(), 1)

    def test_wrong_repo_never_writes(self):
        with self.env(GITHUB_REPOSITORY='someone/other'), mock.patch.object(r, 'http', self.router([])):
            self.assertEqual(r.main(), 1)

    def test_identity_mismatch_blocks_refresh(self):
        def bad_http(url, method='GET', token='', params=None, body=None, headers=None):
            if '/actions/secrets/public-key' in url:
                return dict(KEY)
            if 'graph.instagram.com' in url:
                return {'user_id': '999', 'username': 'notours'}
            return {'id': r.THREADS_USER_ID, 'username': 'khabarminutenepal'}
        with self.env(PREFLIGHT_ONLY='false'), mock.patch.object(r, 'http', bad_http), \
             mock.patch.object(r, 'notice', lambda lines: True):
            self.assertEqual(r.main(), 1)

    def test_malformed_refresh_expiry_refuses_save(self):
        def bad_http(url, method='GET', token='', params=None, body=None, headers=None):
            if '/actions/secrets/public-key' in url:
                return dict(KEY)
            if 'graph.instagram.com' in url and '/me' in url:
                return {'user_id': r.IG_ACCOUNT_ID, 'username': 'khabarminutenepal'}
            if 'graph.threads.com' in url and '/me' in url:
                return {'id': r.THREADS_USER_ID, 'username': 'khabarminutenepal'}
            if 'refresh_access_token' in url:
                return {'access_token': 'NEWTOKEN', 'expires_in': 'soon'}
            raise AssertionError(url)
        saved = []
        with self.env(PREFLIGHT_ONLY='false'), mock.patch.object(r, 'http', bad_http), \
             mock.patch.object(r, 'save_secret', lambda n, v, k: saved.append(n)), \
             mock.patch.object(r, 'notice', lambda lines: True):
            self.assertEqual(r.main(), 1)
        self.assertEqual(saved, [])


class BootstrapT(unittest.TestCase):
    def test_existing_page_token_is_verified_not_overwritten(self):
        saved = []

        def fake_http(url, method='GET', token='', params=None, body=None, headers=None):
            if 'graph.facebook.com' in url and '/me' in url:
                return {'id': r.FB_PAGE_ID, 'name': 'Khabar Minute'}
            raise AssertionError(url)

        env = {'FB_PAGE_TOKEN': 'pagetok', 'BOOTSTRAP_FB_PAGE': 'true'}
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch.object(r, 'http', fake_http), \
             mock.patch.object(r, 'save_secret', lambda n, v, k: saved.append(n)):
            out = r.bootstrap_facebook(dict(KEY))
        self.assertIn('no overwrite', out)
        self.assertEqual(saved, [])

    def test_bootstrap_mints_and_saves_page_token(self):
        saved = []

        def fake_http(url, method='GET', token='', params=None, body=None, headers=None):
            if 'oauth/access_token' in url:
                return {'access_token': 'LONGUSER'}
            if url.startswith('https://graph.facebook.com') and r.FB_PAGE_ID in url:
                return {'id': r.FB_PAGE_ID, 'name': 'Khabar Minute', 'access_token': 'PAGETOKEN'}
            raise AssertionError(url)

        env = {'FB_USER_TOKEN': 'seed', 'FB_APP_SECRET': 'appsecret', 'BOOTSTRAP_FB_PAGE': 'true', 'PREFLIGHT_ONLY': 'false'}
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch.object(r, 'http', fake_http), \
             mock.patch.object(r, 'save_secret', lambda n, v, k: saved.append((n, v))):
            out = r.bootstrap_facebook(dict(KEY))
        self.assertEqual(saved, [('FB_PAGE_TOKEN', 'PAGETOKEN')])

    def test_bootstrap_requires_seed_and_secret(self):
        with mock.patch.dict(os.environ, {'BOOTSTRAP_FB_PAGE': 'true'}, clear=True):
            with self.assertRaises(r.SafeError):
                r.bootstrap_facebook(dict(KEY))

    def test_only_allowed_secret_names_are_written(self):
        with self.assertRaises(r.SafeError):
            r.save_secret('BUFFER_API_KEY', 'x', dict(KEY))


if __name__ == '__main__':
    unittest.main()
