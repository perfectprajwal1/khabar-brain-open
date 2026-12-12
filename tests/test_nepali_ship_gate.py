"""The Nepali words that ship are gated, and the YouTube title is the reel's own hook (main 2026-12-12).

From the content audit: the register rules ran but only advised, a one-word fragment and a truncated loanword could
ship, the frozen Nepali close was not enforced on the news path, and the YouTube title came from the English research
topic. These tests use the audit's own examples.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'validator'))

import frozen_lines_ne as fz
import nepali_ship as ns
import own_metrics


def _line(n, text, role='body'):
    return {'n': n, 'text': text, 'role': role}


GOOD = [_line(1, 'गत्लाङ गाउँको पुरानो पहिचान किन हराउँदै छ?', 'hook'),
        _line(2, 'पहिले यहाँ ढुङ्गाको गारो र काठको छानाका घर थिए।'),
        _line(3, fz.SIGNOFF_NE, 'takeaway')]


def test_a_good_nepali_script_ships():
    assert ns.problems(GOOD) == []


def test_a_one_word_fragment_is_refused():
    lines = [_line(1, 'गत्लाङ गाउँको पहिचान किन हराउँदै छ?', 'hook'), _line(2, 'अनि।'), _line(3, fz.SIGNOFF_NE)]
    got = ns.problems(lines)
    assert any('one-word sentence' in p for p in got), got


def test_a_hyphen_joining_one_letter_is_refused():
    lines = [GOOD[0], _line(2, 'ट्रयाप-ज किरा यहाँ पाइन्छ।'), _line(3, fz.SIGNOFF_NE)]
    got = ns.problems(lines)
    assert any('hyphen joins a one-letter part' in p for p in got), got


def test_the_close_must_be_the_frozen_signoff():
    lines = [GOOD[0], GOOD[1], _line(3, 'तपाईं के बुझ्नुहुन्छ? तल कमेन्ट गर्नुहोस्।', 'takeaway')]
    got = ns.problems(lines)
    assert any('not the frozen Nepali sign-off' in p for p in got), got


def test_a_near_miss_of_a_frozen_line_is_refused():
    rehook = [v for v in fz.NE_VALUES if v != fz.SIGNOFF_NE][0]
    near = rehook.replace('।', '') + ' नै हो।'
    lines = [GOOD[0], _line(2, near), _line(3, fz.SIGNOFF_NE)]
    got = ns.problems(lines)
    assert any('near-miss of a frozen line' in p for p in got), got


def test_english_lines_are_not_checked_here():
    lines = [_line(1, 'Why is this village losing its old face?', 'hook'), _line(2, 'And.')]
    assert ns.problems(lines) == []


def test_the_prevoice_gate_treats_register_hits_as_blocking():
    src = (ROOT / 'scripts/prevoice_gates.py').read_text(encoding='utf-8')
    assert "problems += ['register: ' + h for h in register_hits(lines)]" in src
    assert "advisory += ['register: ' + h for h in register_hits(lines)]" not in src
    assert 'nepali_ship' in src


def test_the_youtube_title_is_the_hook_not_the_english_topic(tmp_path):
    import subprocess
    story = tmp_path / 'story'
    story.mkdir()
    (story / 'script.json').write_text(json.dumps({'lines': [
        {'n': 1, 'text': 'गत्लाङ गाउँको पुरानो पहिचान किन हराउँदै छ?', 'role': 'hook'}]}), encoding='utf-8')
    (story / 'research.json').write_text(json.dumps({'topic': 'A brine pool under the sea', 'claims': []}),
                                         encoding='utf-8')
    subprocess.run([sys.executable, str(ROOT / 'scripts/make_caption.py'), str(story)], check=True, capture_output=True)
    title = (story / 'title.txt').read_text(encoding='utf-8').strip()
    assert title.startswith('गत्लाङ'), title          # the hook the reel opens with
    assert 'brine' not in title


def test_own_metrics_is_inert_without_a_channel_id(monkeypatch):
    monkeypatch.delenv('OWN_CHANNEL_ID', raising=False)
    monkeypatch.delenv('YOUTUBE_API_KEY', raising=False)
    called = []

    def opener(*a, **k):
        called.append(a)
        raise AssertionError('own metrics must not touch the network when it is not configured')

    got = own_metrics.report({'posts': [{'channels': [{'service': 'youtube', 'post_id': 'v1'}]}]}, opener=opener)
    assert got['configured'] is False and got['videos'] == {}
    assert called == []


def test_own_metrics_reads_the_ledger_ids_and_never_raises(monkeypatch):
    monkeypatch.setenv('OWN_CHANNEL_ID', 'UC_test')
    monkeypatch.setenv('YOUTUBE_API_KEY', 'k')
    ledger = {'posts': [{'channels': [{'service': 'youtube', 'post_id': 'v1'},
                                      {'service': 'tiktok', 'post_id': 'x'}]}]}
    assert own_metrics.video_ids(ledger) == ['v1']

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({'items': [{'id': 'v1', 'statistics': {'viewCount': '12', 'likeCount': '3',
                                                                     'commentCount': '1'}}]}).encode()

    got = own_metrics.report(ledger, opener=lambda *a, **k: Resp())
    assert got['videos']['v1'] == {'views': 12, 'likes': 3, 'comments': 1}

    def boom(*a, **k):
        raise OSError('network down')

    got = own_metrics.report(ledger, opener=boom)
    assert got['videos'] == {} and 'unavailable' in got['note']
