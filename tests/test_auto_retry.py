import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
import auto_retry as r


def test_retry_then_caps():
    assert r.decide(1, 4, '', 2) == 'retry'
    assert r.decide(4, 4, '', 2) == 'stop-cap'


def test_provider_limit_stops_first():
    assert r.decide(0, 4, 'HTTP 429 quota exceeded', 3) == 'stop-provider'


def test_no_stories_left_stops():
    assert r.decide(0, 4, '', 0) == 'stop-no-stories'
    assert r.decide(0, 4, '', None) == 'retry'
