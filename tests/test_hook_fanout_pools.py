"""GLM 2026-12-05 fix 5: hook fan-out pre-checks candidates against the rules the writer
actually faces, per cited claim (digit ban, per-claim pool, quote-support features)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
from hook_fanout import fanout

RESEARCH = {'claims': [
    {'id': 'c1', 'text': 'Mars is a rocky planet.',
     'sources': [{'quote': 'Mars is a rocky planet orbiting the sun.'}]},
    {'id': 'c2', 'text': 'Venus spins backwards slowly.',
     'sources': [{'quote': 'Venus rotates backwards, a slow spin unlike other planets.'}]}]}


def _run(hooks):
    def fake(prompt):
        return {'hooks': hooks}, {}
    return fake


def test_digit_hook_rejected():
    out = fanout(RESEARCH, _run([{'n': 1, 'mechanism': 'number', 'text': 'Mars has 2 moons', 'drop': False}]))
    assert out == []


def test_per_claim_pool_match_carries_claim_id():
    out = fanout(RESEARCH, _run([{'n': 1, 'mechanism': 'bold claim', 'text': 'venus spins backwards', 'drop': False}]))
    assert out and out[0]['claim'] == 'c2'


def test_hedge_word_rejected_when_cited_evidence_never_says_it():
    out = fanout(RESEARCH, _run([{'n': 1, 'mechanism': 'question', 'text': 'about venus spins backwards', 'drop': False}]))
    assert out == []


def test_invented_content_word_rejected():
    out = fanout(RESEARCH, _run([{'n': 1, 'mechanism': 'bold claim', 'text': 'mars secretly exploded yesterday', 'drop': False}]))
    assert out == []


def test_words_mixed_across_claims_rejected():
    # 'venus' is c2's word, 'orbiting' is c1's: the old global blob kept this hook and the
    # writer then died citing one claim whose pool lacked the words (2026-12-04 failure mode).
    out = fanout(RESEARCH, _run([{'n': 1, 'mechanism': 'bold claim', 'text': 'venus orbiting the sun', 'drop': False}]))
    assert out == []


def test_malformed_run_returns_empty():
    def bad(prompt):
        raise RuntimeError('provider down')
    assert fanout(RESEARCH, bad) == []
