import json, os, sys, unittest, urllib.error
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import gemini
from gemini import Stop


class FakeHTTPError(urllib.error.HTTPError):
    def __init__(self, code, body):
        super().__init__('u', code, 'm', {}, None)
        self._body = body.encode()

    def read(self, *a):
        return self._body


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return json.dumps(self.payload).encode()


class KeyFailover(unittest.TestCase):
    def setUp(self):
        self.old = dict(os.environ)
        self.old_urlopen = gemini.urllib.request.urlopen
        gemini.SPACING_S = 0
        os.environ['GEMINI_API_KEY'] = 'key-one'
        os.environ['GEMINI_API_KEY_2'] = 'key-two'
        self.used = []

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.old)
        gemini.urllib.request.urlopen = self.old_urlopen

    def mock(self, outcomes):
        it = iter(outcomes)
        def fake(req, timeout=0):
            self.used.append(req.headers.get('X-goog-api-key'))
            outcome = next(it)
            if isinstance(outcome, Exception):
                raise outcome
            return FakeResponse(outcome)
        gemini.urllib.request.urlopen = fake

    def test_429_switches_once_to_second_key(self):
        self.mock([FakeHTTPError(429, '{"error":{}}'), {'candidates': 1}])
        d = gemini._post('m', {})
        self.assertEqual(d, {'candidates': 1})
        self.assertEqual(self.used, ['key-one', 'key-two'])

    def test_both_keys_rejected_stops(self):
        self.mock([FakeHTTPError(429, '{"error":{}}'), FakeHTTPError(401, '{"error":{}}')])
        with self.assertRaises(Stop) as cm:
            gemini._post('m', {})
        self.assertIn('definitely rejected', str(cm.exception))
        self.assertEqual(self.used, ['key-one', 'key-two'])

    def test_unknown_outcome_never_switches(self):
        self.mock([TimeoutError()])
        with self.assertRaises(Stop) as cm:
            gemini._post('m', {})
        self.assertIn('Unknown outcome', str(cm.exception))
        self.assertEqual(self.used, ['key-one'])

    def test_unallowlisted_http_never_switches(self):
        self.mock([FakeHTTPError(500, '{"error":{}}')])
        with self.assertRaises(Stop) as cm:
            gemini._post('m', {})
        self.assertIn('not allowlisted', str(cm.exception))
        self.assertEqual(self.used, ['key-one'])

    def test_single_key_behaves_as_before(self):
        del os.environ['GEMINI_API_KEY_2']
        self.mock([FakeHTTPError(429, '{"error":{"message":"quota"}}')])
        with self.assertRaises(Stop) as cm:
            gemini._post('m', {})
        self.assertIn('429', str(cm.exception))
        self.assertEqual(self.used, ['key-one'])

    def test_key_never_leaks_in_error(self):
        self.mock([FakeHTTPError(400, '{"error":{"message":"bad request with key-one inside"}}')])
        with self.assertRaises(Stop) as cm:
            gemini._post('m', {})
        self.assertNotIn('key-one', str(cm.exception))

    def test_classifier_matches_km_allowlist(self):
        self.assertEqual(gemini.definite_key_rejection(429, '{}'), 'quota/rate rejection')
        self.assertEqual(gemini.definite_key_rejection(401, '{}'), 'authentication rejection')
        self.assertEqual(gemini.definite_key_rejection(403, '{"error":{"details":[{"reason":"API_KEY_INVALID"}]}}'),
                         'key invalid/blocked rejection')
        self.assertEqual(gemini.definite_key_rejection(400, '{"error":{"message":"API key not valid. Please pass a valid API key."}}'),
                         'key invalid/blocked rejection')
        self.assertIsNone(gemini.definite_key_rejection(500, '{}'))
        self.assertIsNone(gemini.definite_key_rejection(403, '{"error":{"message":"some other permission problem"}}'))


if __name__ == '__main__':
    unittest.main()
