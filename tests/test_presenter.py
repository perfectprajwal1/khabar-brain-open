"""The presenter file and the six checks that read it (pk 2026-12-11, "fix everhing spekaing character").

Each blocking check gets a script that trips it and a script that does not, so the gate is proven to fire
rather than assumed to. The advisory checks are proven to stay advisory: they must never stop a reel.
"""
import json
import sys
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

import fact_composer
import frozen_lines_ne as fz
import presenter
import prevoice_gates
import talking_pass_ne as tp

TOPIC = 'Brine pools on the sea floor'
REACTION = presenter.rotation(TOPIC)
REHOOK = fz.FROZEN[fz.REHOOK_EN]
SIGNOFF = fz.SIGNOFF_NE


def reel(reaction=REACTION, close=SIGNOFF, cited_address=False, emotion='thoughtful', rehook=True):
    lines = [
        {'n': 1, 'text': 'के समुद्रभित्र पनि ताल हुन्छन्?', 'claims': [], 'emotion': 'curious'},
        {'n': 2, 'text': 'ब्राइन पुल नुनको पानीले बनेको हुन्छ।', 'claims': ['brine pool'], 'emotion': 'calm'},
    ]
    if reaction:
        lines.append({'n': 3, 'text': reaction, 'claims': [], 'emotion': emotion})
    lines.append({'n': 4, 'text': 'यो पानी अरूभन्दा धेरै भारी हुन्छ।',
                  'claims': ['heavier'], 'emotion': 'calm'})
    if cited_address:
        lines.append({'n': 5, 'text': 'तपाईंले यो देख्नुहुन्छ।', 'claims': ['heavier'], 'emotion': 'calm'})
    if rehook:
        lines.append({'n': 6, 'text': REHOOK, 'claims': [], 'emotion': 'thoughtful'})
    lines.append({'n': 7, 'text': close, 'claims': [], 'emotion': 'curious'})
    for i, line in enumerate(lines, 1):
        line['n'] = i
    return lines


def test_the_file_parses_and_matches_the_code_it_describes():
    meta = presenter.load()
    assert meta['register'] == 'presenter'
    assert meta['reaction_per_reel'] == 1
    assert tuple(presenter.REACTION_NE) == tuple(fz.frozen_ne(p) for p in fact_composer.FIXED_LIBRARY)
    assert set(presenter.REACTION_NE) == set(fz.NE_VALUES) - {fz.SIGNOFF_NE, REHOOK}


def test_a_broken_file_fails_closed(tmp_path):
    path = tmp_path / 'presenter.md'
    path.write_text('---\nid: x\n---\n', encoding='utf-8')
    with pytest.raises(presenter.PresenterError):
        presenter.load(path)
    path.write_text('no frontmatter at all', encoding='utf-8')
    with pytest.raises(presenter.PresenterError):
        presenter.load(path)


def test_a_widened_reaction_cap_in_the_file_is_refused(tmp_path):
    path = tmp_path / 'presenter.md'
    path.write_text(presenter.PRESENTER_FILE.read_text(encoding='utf-8').replace(
        'reaction_per_reel: 1', 'reaction_per_reel: 3'), encoding='utf-8')
    with pytest.raises(presenter.PresenterError):
        presenter.load(path)


def test_rotation_is_deterministic_and_reaches_every_phrase():
    assert presenter.rotation(TOPIC) == presenter.rotation(TOPIC)
    seen = {presenter.rotation('topic %d' % i) for i in range(200)}
    assert seen == set(presenter.REACTION_NE)
    assert presenter.rotation(TOPIC) == presenter.REACTION_NE[
        zlib.crc32(TOPIC.encode()) % len(presenter.REACTION_NE)]


def test_a_clean_reel_passes_with_no_blocking_and_no_advisory():
    blocking, advisory = presenter.problems(reel(), topic=TOPIC)
    assert blocking == []
    assert advisory == []


def test_the_reaction_cap_blocks_on_a_second_fixed_phrase():
    lines = reel()
    lines.insert(-1, {'n': 0, 'text': presenter.REACTION_NE[0], 'claims': [], 'emotion': 'calm'})
    for i, line in enumerate(lines, 1):
        line['n'] = i
    blocking, _ = presenter.problems(lines, topic=TOPIC)
    assert any('reaction phrases on one reel' in p for p in blocking), blocking


def test_addressing_the_viewer_on_a_cited_line_blocks():
    blocking, _ = presenter.problems(reel(cited_address=True), topic=TOPIC)
    assert any('addresses the viewer' in p for p in blocking), blocking


def test_addressing_the_viewer_on_an_uncited_line_is_allowed():
    lines = reel()
    lines.insert(1, {'n': 0, 'text': 'तपाईंले सोच्नुहोला, यो कसरी?', 'claims': [], 'emotion': 'curious'})
    for i, line in enumerate(lines, 1):
        line['n'] = i
    blocking, _ = presenter.problems(lines, topic=TOPIC)
    assert blocking == []


def test_a_close_that_is_not_the_frozen_signoff_blocks():
    blocking, _ = presenter.problems(reel(close='अब के को बारेमा भनौँ?'), topic=TOPIC)
    assert any('frozen sign-off' in p for p in blocking), blocking


def test_a_missing_rehook_is_advisory_only():
    blocking, advisory = presenter.problems(reel(rehook=False), topic=TOPIC)
    assert blocking == []
    assert any('re-hook' in p for p in advisory), advisory


def test_a_reaction_voiced_outside_the_allowlist_is_advisory_only():
    blocking, advisory = presenter.problems(reel(emotion='shout'), topic=TOPIC)
    assert blocking == []
    assert any('voiced' in p for p in advisory), advisory


def test_a_reaction_from_another_topic_is_advisory_only():
    other = next(p for p in presenter.REACTION_NE if p != REACTION)
    blocking, advisory = presenter.problems(reel(reaction=other), topic=TOPIC)
    assert blocking == []
    assert any('rotates to' in p for p in advisory), advisory


def test_the_glue_budget_is_advisory_and_counts_body_lines():
    lines = reel()
    lines.insert(4, {'n': 0, 'text': 'यो तह अरूभन्दा बाक्लो हुन्छ।', 'claims': ['thick'], 'emotion': 'calm'})
    for i, line in enumerate(lines, 1):
        line['n'] = i
    for line in lines:
        if line['n'] in (2, 4, 5):
            line['text'] = 'त्यसैले ' + line['text']
    blocking, advisory = presenter.problems(lines, topic=TOPIC)
    assert blocking == []
    assert any('3 glued body openers' in p for p in advisory), advisory
    assert tp.SPOKEN_GLUE_RE.match('त्यसैले केही')


def test_two_glued_openers_in_a_row_are_advisory_even_inside_the_budget():
    lines = reel()
    lines.insert(2, {'n': 0, 'text': 'यो तह अरूभन्दा बाक्लो हुन्छ।', 'claims': ['thick'], 'emotion': 'calm'})
    for i, line in enumerate(lines, 1):
        line['n'] = i
    for line in lines:
        if line['n'] in (2, 3):
            line['text'] = 'त्यसैले ' + line['text']
    blocking, advisory = presenter.problems(lines, topic=TOPIC)
    assert blocking == []
    assert any('two glued openers in a row' in p for p in advisory), advisory


def test_the_gate_runs_inside_prevoice_gates(tmp_path, monkeypatch):
    """Wiring proof: a bad close reaches the pre-voice gate's blocking list, so it stops the run.

    content-drift needs a whole attempt on disk; it is stubbed here so this test proves the presenter wiring
    and nothing else."""
    monkeypatch.setattr(prevoice_gates.content_drift, 'run', lambda attempt: [])
    attempt = tmp_path / 'attempt'
    attempt.mkdir()
    (attempt / 'script_humanized.json').write_text(
        json.dumps({'lines': reel(close='अब के को बारेमा भनौँ?')}, ensure_ascii=False), encoding='utf-8')
    (attempt / 'selection.json').write_text(json.dumps({'topic': TOPIC}), encoding='utf-8')
    (attempt / 'script-en.json').write_text(json.dumps({'lines': [
        {'n': 1, 'text': 'Do brine pools exist under the sea?'},
        {'n': 2, 'text': 'A brine pool is made of salt water.'}]}), encoding='utf-8')
    blocking, _advisory = prevoice_gates.run(attempt)
    assert any('presenter: the close is not the frozen sign-off' in p for p in blocking), blocking


def _variant(tmp_path, **changes):
    text = presenter.PRESENTER_FILE.read_text(encoding='utf-8')
    for key, value in changes.items():
        old = [line for line in text.splitlines() if line.startswith(key + ':')][0]
        text = text.replace(old, '%s: %s' % (key, value), 1)
    path = tmp_path / 'presenter.md'
    path.write_text(text, encoding='utf-8')
    return path


def test_a_voice_that_is_not_the_pipeline_voice_fails_closed(tmp_path):
    with pytest.raises(presenter.PresenterError, match='presenter voice'):
        presenter.load(_variant(tmp_path, voice='Puck'))


def test_an_honorific_the_register_gate_refuses_fails_closed(tmp_path):
    with pytest.raises(presenter.PresenterError, match='honorific'):
        presenter.load(_variant(tmp_path, honorific='हजुर'))


def test_a_language_other_than_nepali_fails_closed(tmp_path):
    with pytest.raises(presenter.PresenterError, match='Nepali'):
        presenter.load(_variant(tmp_path, language='en'))
