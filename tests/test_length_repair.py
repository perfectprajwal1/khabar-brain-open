"""One evidence-backed line added by code when the writer lands short (main 2026-12-12).

Four runs drafted 72 words against a 75 floor while reporting word_count 82 and 86, so the repair counts in
code and adds exactly one line at a time, each judged by the caller's own per-line checks.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import length_repair  # noqa: E402

RESEARCH = {'claims': [
    {'id': 'c1', 'text': 'Venus spins slowly in the opposite direction from most planets',
     'sources': [{'url': 'https://a', 'quotes': ['Venus spins slowly in the opposite direction from most planets']}]},
    {'id': 'c2', 'text': 'Venus is the second planet from the Sun',
     'sources': [{'url': 'https://a', 'quotes': ['Venus is the second planet from the Sun, and our closest planetary neighbor']}]},
]}


def SCRIPT(words_per_line=(12, 12, 12, 12, 12, 12)):
    lines = [{'n': i + 1, 'text': ' '.join(['word'] * w), 'claims': ['c1'], 'emotion': 'curious', 'role': 'body'}
             for i, w in enumerate(words_per_line)]
    lines[0]['role'] = 'hook'
    lines[-1]['role'] = 'takeaway'
    return {'lines': lines}


def test_word_count_sums_every_line():
    assert length_repair.word_count(SCRIPT()['lines']) == 72


def test_only_a_band_error_counts_as_short():
    assert length_repair.is_short_band_error(['New-story script must contain 75-95 words before voice (this draft has 72 words)'])
    assert not length_repair.is_short_band_error(['line 1: hook must be the chosen fan-out hook exactly'])
    assert not length_repair.is_short_band_error([])


def test_the_claim_with_the_most_unspoken_quoted_words_is_chosen():
    spoken = 'Venus spins slowly in the opposite direction from most planets'
    claim = length_repair.pick_claim(RESEARCH, spoken)
    assert claim['id'] == 'c2'


def test_a_good_line_is_added_and_the_takeaway_stays_last():
    script = SCRIPT()
    reply = {'text': 'Venus is the second planet from the Sun and our neighbour'}
    out, added, notes = length_repair.add_lines(script, RESEARCH, lambda p: reply, lambda l: [], band_floor=75)
    assert added == 1
    assert length_repair.word_count(out['lines']) > 72
    assert out['lines'][-1]['role'] == 'takeaway'
    assert [l['n'] for l in out['lines']] == list(range(1, len(out['lines']) + 1))
    assert out['lines'][-2]['text'] == reply['text']


def test_a_line_that_fails_the_checks_is_refused_and_the_script_is_untouched():
    script = SCRIPT()
    out, added, notes = length_repair.add_lines(
        script, RESEARCH, lambda p: {'text': 'Venus is bigger than the Sun'}, lambda l: ['c2: not in quote'], band_floor=75)
    assert added == 0
    assert out == script
    assert 'refused' in notes[0]


def test_a_reply_in_the_script_shape_still_yields_one_line():
    script = SCRIPT()
    reply = {'lines': [{'n': 1, 'text': 'Venus is the second planet from the Sun and our neighbour'}]}
    out, added, _ = length_repair.add_lines(script, RESEARCH, lambda p: reply, lambda l: [], band_floor=75)
    assert added == 1
    assert out['lines'][-2]['text'] == reply['lines'][0]['text']


def test_a_reply_wrapped_with_its_metadata_still_yields_one_line():
    # llm.run returns (reply, meta); the first version of this repair read the tuple as the reply
    script = SCRIPT()
    reply = ({'text': 'Venus is the second planet from the Sun and our neighbour'}, {'provider': 'gemini'})
    out, added, _ = length_repair.add_lines(script, RESEARCH, lambda p: reply, lambda l: [], band_floor=75)
    assert added == 1


def test_it_stops_after_two_added_lines():
    script = SCRIPT((10, 10, 10, 10, 10, 10))
    out, added, notes = length_repair.add_lines(
        script, RESEARCH, lambda p: {'text': 'one two three'}, lambda l: [], band_floor=95)
    assert added == length_repair.MAX_ADDED_LINES


def test_no_request_is_made_when_the_draft_already_reaches_the_floor():
    calls = []
    out, added, _ = length_repair.add_lines(SCRIPT(), RESEARCH, lambda p: calls.append(p), lambda l: [], band_floor=70)
    assert added == 0 and calls == []
