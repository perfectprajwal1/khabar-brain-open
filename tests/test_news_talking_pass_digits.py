"""The Nepali talking pass must not be able to change a digit, and must be told the window it is measured against.

Run 49804282377 (news-69025662) died at the writer: line 3 changed २०७२ into दुई हजार on both attempts, and the
pass's own prompt was telling the model to do exactly that ("No digits in the spoken text: write the number the way
it is said") while its check rejected it. Both answers were refused, so the story could never converge.
"""
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

import bounded_repair  # noqa: E402
import talking_pass_ne as tp  # noqa: E402

LINE = {'n': 3, 'text': '२०७२ सालको भूकम्पपछि पुनर्निर्माणको शैली फेरियो', 'claims': [], 'emotion': 'serious', 'role': 'body'}


def _capture(keep_digits):
    seen = {}

    def fake_generate(stage, prompt, request, validate, normalize=lambda x: x, log_path=None, max_repairs=3):
        seen['prompt'] = prompt
        seen['validate'] = validate
        raise bounded_repair.StageRejected('captured for the test')

    original = bounded_repair.generate
    bounded_repair.generate = fake_generate
    try:
        tp._talk_subset([dict(LINE)], run=lambda *a, **k: None, keep_digits=keep_digits)
    finally:
        bounded_repair.generate = original
    return seen


def test_the_pass_is_not_told_to_spell_out_digits_and_is_told_the_real_window():
    seen = _capture(keep_digits=True)
    assert 'No digits in the spoken text' not in seen['prompt']
    assert 'the check accepts' in seen['prompt']


def test_a_changed_digit_is_rejected_before_any_other_check():
    seen = _capture(keep_digits=True)
    errors = seen['validate']({'lines': [{'n': 3, 'text': 'दुई हजार बहत्तर सालको भूकम्पपछि पुनर्निर्माणको शैली फेरियो'}]})
    assert any('DIGITS CHANGED' in e for e in errors), errors


def test_a_kept_digit_raises_no_digit_error():
    seen = _capture(keep_digits=True)
    errors = seen['validate']({'lines': [dict(LINE)]})
    assert not any('DIGITS CHANGED' in e or 'NUMBER WORDS CHANGED' in e for e in errors), errors


def test_the_news_path_gets_room_to_converge_and_the_reserve_does_not(monkeypatch):
    monkeypatch.delenv('TOPIC_CALL_BUDGET', raising=False)
    monkeypatch.setenv('KB_NEWS_PATH', 'news')
    assert importlib.reload(bounded_repair).TOPIC_CALL_BUDGET == 7
    monkeypatch.setenv('KB_NEWS_PATH', 'reserve')
    assert importlib.reload(bounded_repair).TOPIC_CALL_BUDGET == 3
    monkeypatch.delenv('KB_NEWS_PATH', raising=False)
    assert importlib.reload(bounded_repair).TOPIC_CALL_BUDGET == 3


def test_the_writer_checks_the_emotion_key_as_a_closed_set_and_never_maps_one():
    """Run 49811623039 died at M02 with line 5 emotion 'concerned' after the one emotion-key ask had already run.

    The fix makes an invented key a writer-side shape error, so the writer repairs it while it still has calls.
    pk's rule stands: an unknown key is never silently replaced, so this also pins that no synonym map exists.
    """
    source = (ROOT / 'scripts' / 'brain.py').read_text()
    assert '_EMO_KEYS = sorted(k for k in STYLES' in source
    assert "_bad_emo=[l for l in value['lines'] if str(l.get('emotion') or '').strip() not in _EMO_KEYS]" in source
    assert '_EMO_SHAPE' in source
    for mapping in ("'concerned': 'worried'", '"concerned": "worried"', "concerned' -> 'worried'"):
        assert mapping not in source, 'pk 2026-12-10: no silent remap of an emotion key'


def test_a_rewrite_shorter_than_its_input_is_refused_before_the_band_check():
    """The pass shrank 69 words to 62, 67, then 56 on runs 49804282377 / 49811623039 / 49819370322."""
    orig = [{'n': 1, 'text': 'एक दुई तीन चार पाँच छ सात आठ नौ दश'}]  # 10 words
    short = {'lines': [{'n': 1, 'text': 'एक दुई तीन चार पाँच'}]}       # 5 words
    same = {'lines': [{'n': 1, 'text': 'एक दुई तीन चार पाँच छ सात आठ नौ दश'}]}
    assert tp.length_floor(short, orig), 'a rewrite that loses words must be refused'
    assert 'the input is 10' in tp.length_floor(short, orig)[0]
    assert tp.length_floor(same, orig) == []
