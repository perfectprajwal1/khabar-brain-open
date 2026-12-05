import io
import sys
import urllib.error
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import sourcepack

WIKI = 'https://en.wikipedia.org/w/api.php?action=query&titles=Lumbini'
OTHER = 'https://www.example.com/article'


class _Resp:
    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _err(code, retry_after=None):
    headers = {'Retry-After': retry_after} if retry_after else {}
    return urllib.error.HTTPError('u', code, 'limited', headers, io.BytesIO(b''))


def test_wikipedia_429_retried_once_with_retry_after(monkeypatch):
    calls = []
    sleeps = []

    def fake_urlopen(req, timeout=30):
        calls.append(req.full_url)
        if len(calls) == 1:
            raise _err(429, retry_after='7')
        return _Resp(b'{"ok": true}')

    monkeypatch.setattr(sourcepack.urllib.request, 'urlopen', fake_urlopen)
    monkeypatch.setattr(sourcepack.time, 'sleep', sleeps.append)
    assert sourcepack.get(WIKI) == '{"ok": true}'
    assert calls == [WIKI, WIKI]
    assert sleeps == [7.0]


def test_second_429_raises_unchanged(monkeypatch):
    monkeypatch.setattr(sourcepack.time, 'sleep', lambda s: None)

    def always_limited(req, timeout=30):
        raise _err(429, retry_after='1')

    monkeypatch.setattr(sourcepack.urllib.request, 'urlopen', always_limited)
    try:
        sourcepack.get(WIKI)
        assert False, 'expected HTTPError'
    except urllib.error.HTTPError as e:
        assert e.code == 429


def test_non_wikimedia_429_never_retried(monkeypatch):
    sleeps = []
    calls = []

    def limited(req, timeout=30):
        calls.append(req.full_url)
        raise _err(429, retry_after='1')

    monkeypatch.setattr(sourcepack.urllib.request, 'urlopen', limited)
    monkeypatch.setattr(sourcepack.time, 'sleep', sleeps.append)
    try:
        sourcepack.get(OTHER)
        assert False, 'expected HTTPError'
    except urllib.error.HTTPError:
        pass
    # The throttled domain is never retried or slept on. A Wayback fallback (2026-12-05,
    # GLM glm11) may call archive.org instead - a different host, not a retry of the domain.
    # (The availability API URL carries the original URL as a quoted parameter, so check hosts.)
    assert calls == [OTHER] or all(c.startswith('https://archive.org/') for c in calls[1:]), calls
    assert sleeps == []


def test_retry_after_capped_at_30(monkeypatch):
    sleeps = []

    def limited(req, timeout=30):
        raise _err(429, retry_after='3600')

    monkeypatch.setattr(sourcepack.urllib.request, 'urlopen', limited)
    monkeypatch.setattr(sourcepack.time, 'sleep', sleeps.append)
    try:
        sourcepack.get(WIKI)
    except urllib.error.HTTPError:
        pass
    assert sleeps == [30.0]


def test_negative_or_nan_retry_after_never_crashes_sleep(monkeypatch):
    for bad in ('-5', 'nan'):
        sleeps = []
        calls = []

        def limited(req, timeout=30, _bad=bad):
            calls.append(1)
            raise _err(429, retry_after=_bad)

        monkeypatch.setattr(sourcepack.urllib.request, 'urlopen', limited)
        monkeypatch.setattr(sourcepack.time, 'sleep', sleeps.append)
        try:
            sourcepack.get(WIKI)
            assert False, 'expected HTTPError'
        except urllib.error.HTTPError as e:
            assert e.code == 429  # still the source-limit error, never a sleep ValueError
        assert sleeps and 0.0 <= sleeps[0] <= 30.0


def test_user_agent_is_descriptive_with_contact():
    ua = sourcepack.UA['User-Agent']
    assert 'KhabarBrain' in ua
    assert 'github.com/perfectprajwal1/khabar-brain-open' in ua
