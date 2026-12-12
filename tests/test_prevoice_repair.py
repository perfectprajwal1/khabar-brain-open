"""One bounded repair before a pre-voice refusal stands, and the channel id is looked up not asked for (main 2026-12-12).

main: "Feed the blocking reasons back into the writer the way the existing retry loop does, bounded, and if the second
attempt still fails then it fails closed as it does now" and "Resolve it yourself from the handle with the Data API ...
He should not be asked for something we can look up."
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

import own_metrics
import prevoice_repair as pvr

LINES = [
    {'n': 1, 'text': 'गत्लाङ गाउँको पुरानो पहिचान किन हराउँदै छ?', 'claims': ['c1'], 'emotion': 'curious',
     'role': 'hook'},
    {'n': 2, 'text': 'अनि।', 'claims': ['c2'], 'emotion': 'serious', 'role': 'body'},
    {'n': 3, 'text': 'अर्को के बुझाउने? तल कमेन्ट गर्नुहोस्।', 'claims': [], 'emotion': 'calm', 'role': 'takeaway'},
]
PROBLEMS = ['nepali: line 2: one-word sentence \'अनि\' is not a spoken line',
            'typography: line 3 (takeaway): a word is longer than the line']


def test_only_the_refused_lines_are_named_in_the_ask():
    assert pvr.offending_lines(PROBLEMS, LINES) == [2, 3]
    p = pvr.prompt(LINES, PROBLEMS)
    assert 'Lines to fix: 2, 3' in p
    assert 'one-word sentence' in p            # the reason itself goes back to the writer
    assert 'Do not change any other line' in p


def test_the_repair_carries_metadata_and_never_takes_it_from_the_model():
    answer = {'lines': [{'n': 1, 'text': 'गत्लाङ गाउँको पुरानो पहिचान किन हराउँदै छ?'},
                        # a repair may only reuse words the script already used (2026-12-12, audit)
                        {'n': 2, 'text': 'अनि किन हराउँदै छ तल कमेन्ट गर्नुहोस्।', 'claims': ['WRONG'],
                         'emotion': 'sad'},
                        {'n': 3, 'text': 'अर्को के बुझाउने? तल कमेन्ट गर्नुहोस्।'}]}
    fixed, why = pvr.apply(LINES, answer)
    assert why == ''
    assert fixed[1]['claims'] == ['c2'] and fixed[1]['emotion'] == 'serious'   # carried, not the model's
    assert fixed[1]['text'] == 'अनि किन हराउँदै छ तल कमेन्ट गर्नुहोस्।'        # the words are the model's
    assert [l['n'] for l in fixed] == [1, 2, 3]


def test_a_repair_that_changes_the_shape_is_refused():
    fixed, why = pvr.apply(LINES, {'lines': [{'text': 'एक'}]})
    assert fixed is None and 'line count' in why
    fixed, why = pvr.apply(LINES, {'lines': [{'text': 'एक'}, {'text': ''}, {'text': 'तीन'}]})
    assert fixed is None and 'empty line' in why
    fixed, why = pvr.apply(LINES, None)
    assert fixed is None and 'no lines' in why


def test_the_retry_is_bounded_and_the_gate_reruns(monkeypatch):
    """The brain wiring: one ask, then the SAME gates run again, and a still-failing script still stops the run."""
    src = (ROOT / 'scripts/brain.py').read_text(encoding='utf-8')
    assert 'prevoice_repair' in src
    assert src.count('prevoice_gates.run(out') >= 2          # the gates are re-run, not bypassed
    block = src[src.index('if _pv_blocking:'):src.index("raise SystemExit('Pre-voice gates refused")]
    assert 'if _budget_left()' in block                      # no second call when the topic has none left
    assert block.count('llm.run(') == 1                      # exactly one repair ask


def test_the_channel_id_is_resolved_from_the_handle(monkeypatch):
    monkeypatch.delenv('YOUTUBE_API_KEY', raising=False)
    assert own_metrics.resolve_handle('@KhabarMinuteNepal') == ''     # no key: no request, no guess

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({'items': [{'id': 'UC_khabar'}]}).encode()

    assert own_metrics.resolve_handle('@KhabarMinuteNepal', key='k', opener=lambda *a, **k: Resp()) == 'UC_khabar'

    class Empty:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({'items': []}).encode()

    assert own_metrics.resolve_handle('@nope', key='k', opener=lambda *a, **k: Empty()) == ''

    def boom(*a, **k):
        raise OSError('down')

    assert own_metrics.resolve_handle('@x', key='k', opener=boom) == ''
