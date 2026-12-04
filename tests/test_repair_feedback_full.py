"""GLM 2026-12-05 fix 3: repair feedback is capped at 3500, not 900, so the exact failing
words in the checker errors actually reach the model on the repair attempt."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import bounded_repair


def test_repair_feedback_not_truncated_at_900():
    bounded_repair.CALLS = 0
    bounded_repair._TOPIC_START = None
    marker = 'ZZMARKERZZ'
    # One error string longer than the old 900-char cap, marker beyond the old cut.
    long_error = 'x' * 950 + marker + 'y' * 100
    seen_prompts = []

    def fake_request(prompt):
        seen_prompts.append(prompt)
        return {'lines': []}, {}

    def always_fail(value):
        return [long_error]

    try:
        bounded_repair.generate('writer', 'base prompt', fake_request, always_fail, max_repairs=1)
        raise AssertionError('generate should have raised StageRejected')
    except bounded_repair.StageRejected:
        pass
    finally:
        bounded_repair.CALLS = 0
        bounded_repair._TOPIC_START = None
    assert len(seen_prompts) == 2
    assert marker in seen_prompts[1], 'repair feedback still truncated below the marker'
