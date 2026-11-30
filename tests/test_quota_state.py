import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import quota_state


def _fresh(tmp_path, monkeypatch):
    monkeypatch.setenv('KB_QUOTA_STATE', str(tmp_path / 'quota_state.json'))


def test_unblocked_by_default(tmp_path, monkeypatch):
    _fresh(tmp_path, monkeypatch)
    assert quota_state.is_blocked('gemini') is None
    assert quota_state.blocked_summary() == []


def test_mark_daily_blocks_until_next_utc_midnight(tmp_path, monkeypatch):
    _fresh(tmp_path, monkeypatch)
    until = quota_state.mark('gemini')
    assert until != 'unknown'
    assert quota_state.is_blocked('gemini') == until
    assert any('gemini blocked until' in s for s in quota_state.blocked_summary())


def test_unknown_provider_marks_unknown(tmp_path, monkeypatch):
    _fresh(tmp_path, monkeypatch)
    assert quota_state.mark('some-other') == 'unknown'
    assert quota_state.is_blocked('some-other') == 'unknown'


def test_expired_block_clears(tmp_path, monkeypatch):
    _fresh(tmp_path, monkeypatch)
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    quota_state.mark('nvidia', until=past)
    assert quota_state.is_blocked('nvidia') is None


def test_future_block_holds(tmp_path, monkeypatch):
    _fresh(tmp_path, monkeypatch)
    future = (datetime.now(timezone.utc) + timedelta(hours=6)).isoformat()
    quota_state.mark('groq', until=future)
    assert quota_state.is_blocked('groq') == future
