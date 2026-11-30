import pytest


@pytest.fixture(autouse=True)
def _isolated_quota_state(tmp_path, monkeypatch):
    """Provider quota marks from one test must never leak into another."""
    monkeypatch.setenv('KB_QUOTA_STATE', str(tmp_path / 'quota_state.json'))
