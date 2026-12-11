"""A request record must say what the request cost and why it stopped, not only what came back.

2026-12-11: a 32-word story could not be diagnosed from the artifact, because the record held only the response
text. finish_reason and the token budget are what separate a truncated answer from a model that chose to stop.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from request_checkpoint import Checkpoints  # noqa: E402


def test_the_record_carries_the_request_meta(tmp_path):
    cp = Checkpoints(tmp_path)
    meta = {'provider': 'nvidia', 'model': 'x', 'max_tokens': 4000, 'finish_reason': 'stop',
            'response_words': 64, 'response_chars': 400}
    out = cp.run('k', lambda: 'the text', meta=lambda: dict(meta))
    assert out == 'the text'
    saved = json.loads(next(Path(tmp_path).glob('*.json')).read_text())
    assert saved['state'] == 'complete' and saved['result'] == 'the text'
    assert saved['meta']['finish_reason'] == 'stop'
    assert saved['meta']['max_tokens'] == 4000
    assert saved['meta']['response_words'] == 64


def test_a_record_without_meta_still_works(tmp_path):
    cp = Checkpoints(tmp_path)
    assert cp.run('k2', lambda: 'text') == 'text'
    saved = json.loads(next(Path(tmp_path).glob('*.json')).read_text())
    assert 'meta' not in saved


def test_a_broken_meta_callable_never_loses_the_result(tmp_path):
    cp = Checkpoints(tmp_path)

    def boom():
        raise RuntimeError('nope')

    assert cp.run('k3', lambda: 'text', meta=boom) == 'text'
