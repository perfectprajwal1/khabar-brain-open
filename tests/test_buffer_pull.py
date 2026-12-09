"""pk 2026-12-10 via main: "Pull it." A scheduled reel that must not go out is deleted through
Buffer's own API, and the ledger entry is marked 'pulled' - never removed, so the attempt still
counts toward the daily cap and the record that it was booked once survives.

No network here: buffer_post.gql is stubbed.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import buffer_post
import buffer_pull


def _run(monkeypatch, reply, post_id='post-1', source_run='48419854032'):
    calls = []

    def fake_gql(key, query, variables=None):
        calls.append((query, variables))
        return reply

    monkeypatch.setattr(buffer_post, 'gql', fake_gql)
    monkeypatch.setattr(buffer_post, 'commit_ledger', lambda msg: True)
    monkeypatch.setenv('BUFFER_API_KEY', 'k')
    monkeypatch.setenv('BUFFER_POST_ID', post_id)
    monkeypatch.setenv('SOURCE_RUN', source_run)
    return calls


def test_delete_success_marks_the_ledger_entry_pulled(monkeypatch, tmp_path):
    calls = _run(monkeypatch, {'data': {'deletePost': {'id': 'post-1'}}})
    (tmp_path / 'assets').mkdir()
    ledger = {'posts': [{'source_run': '48419854032', 'status': 'scheduled', 'post_id': 'post-1'}]}
    (tmp_path / 'assets' / 'posted_ledger.json').write_text(json.dumps(ledger))
    monkeypatch.chdir(tmp_path)
    assert buffer_pull.main() == 0
    assert 'deletePost' in calls[0][0]
    assert calls[0][1] == {'input': {'id': 'post-1'}}
    entry = json.loads((tmp_path / 'assets' / 'posted_ledger.json').read_text())['posts'][0]
    assert entry['status'] == 'pulled'
    assert entry['pulled_at']


def test_refused_delete_fails_closed_and_leaves_the_ledger_alone(monkeypatch, tmp_path):
    _run(monkeypatch, {'data': {'deletePost': {'message': 'post not found'}}})
    (tmp_path / 'assets').mkdir()
    ledger = {'posts': [{'source_run': '48419854032', 'status': 'scheduled', 'post_id': 'post-1'}]}
    (tmp_path / 'assets' / 'posted_ledger.json').write_text(json.dumps(ledger))
    monkeypatch.chdir(tmp_path)
    assert buffer_pull.main() == 1
    entry = json.loads((tmp_path / 'assets' / 'posted_ledger.json').read_text())['posts'][0]
    assert entry['status'] == 'scheduled'


def test_no_post_id_is_refused_before_any_call(monkeypatch):
    calls = _run(monkeypatch, {'data': {'deletePost': {'id': 'post-1'}}}, post_id='')
    assert buffer_pull.main() == 1
    assert calls == []
