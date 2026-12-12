"""The 2026-12-12 audit fixes (main's list, after the multichannel change).

Each test here failed before its fix. Nothing in this file loosens a gate: every one of them is a case where the gate,
the poster or a workflow could not read something it was already supposed to read, or where a rule was enforced in
name only.
"""
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from unittest import mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import buffer_gate as g          # noqa: E402
import buffer_post as bp         # noqa: E402
import nepali_ship as ns         # noqa: E402
import prevoice_repair as pvr    # noqa: E402

VIDEO = {'width': 1080, 'height': 1920, 'pix_fmt': 'yuv420p', 'duration': 29.5, 'bytes': 8_000_000}
VOICE = {'used': 'km', 'primary': 'km', 'fell_back': False}


def cfg3(**kw):
    c = {'enabled': True, 'max_posts_per_day': 4, 'ai_label': 'on', 'post_mode': 'immediate',
         'channels': ['tiktok', 'youtube', 'facebook'], 'caption': 'About 71 percent\n#khabarminute'}
    c.update(kw)
    return c


# ------------------------------------------------------------------------------------------------ the gate

def gate_step_env():
    """The Gate step's own env block, read out of the upload workflow that runs it."""
    text = (ROOT / '.github/workflows/khabar-brain-buffer-upload.yml').read_text()
    step = re.search(r'- name: Gate \(checks only, no network\)\n(.*?)\n      - name: ', text, re.S)
    assert step, 'the Gate step is not in the upload workflow'
    body = step.group(1)
    run = re.search(r'\n        run: (.*)', body)
    assert run, 'the Gate step has no run line'
    env = {k: None for k in re.findall(r'\n          ([A-Z_]+): ', body)}
    return env, run.group(1).strip()


def test_the_workflows_own_gate_invocation_allows_a_three_channel_post(tmp_path):
    """Run exactly what the upload workflow runs: its env, its command, its entry point.

    Before this fix the workflow passed no CHANNELS, main() fell back to 'tiktok', and decide() compared that to
    auto_post.json's three channels, so EVERY automatic post was refused for a reason that was not the cap.
    """
    env_keys, run_line = gate_step_env()
    assert run_line == 'python scripts/buffer_gate.py'
    assert 'CHANNELS' not in env_keys, 'the gate must not depend on a channel list the workflow has to remember'

    (tmp_path / 'assets').mkdir()
    (tmp_path / 'reel').mkdir()
    (tmp_path / 'assets/auto_post.json').write_text(json.dumps(cfg3()))
    (tmp_path / 'assets/posted_ledger.json').write_text(json.dumps({'posts': []}))
    (tmp_path / 'assets/voice_ok.json').write_text(json.dumps({'top_runs': []}))
    (tmp_path / 'reel/draft_reel.mp4').write_bytes(b'\x00' * 64)
    (tmp_path / 'reel/caption_post.txt').write_text('About 71 percent\n#khabarminute')
    (tmp_path / 'reel/tts-route.json').write_text(json.dumps(VOICE))
    (tmp_path / 'reel/join-meta.json').write_text(json.dumps({'top_run': '48949976114', 'lang': 'ne'}))
    out = tmp_path / 'gh_output'
    out.write_text('')

    env = {'MODE': 'auto', 'SOURCE_RUN': '48949976114', 'SOURCE_CONCLUSION': 'success',
           'VIDEO': 'reel/draft_reel.mp4', 'CAPTION_FILE': 'reel/caption_post.txt',
           'HAVE_KEY': 'yes', 'VOICE_OK': 'no', 'GITHUB_OUTPUT': str(out)}
    # every key the workflow sets must be one this test supplies, or a new load-bearing env var went unnoticed
    assert set(env_keys) - set(env) - {'AI_LABEL'} == set()

    cwd = os.getcwd()
    os.chdir(tmp_path)
    try:
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch.object(g, 'probe', lambda p: VIDEO):
            g.main()
    finally:
        os.chdir(cwd)
    assert 'allowed=true' in out.read_text()


def test_a_refused_entry_does_not_block_the_reel_forever():
    led = {'posts': [{'source_run': '48949976114', 'status': 'refused', 'at': '2026-12-12T10:00:00+00:00'}]}
    allowed, why = g.decide('auto', cfg3(), led, __import__('datetime').datetime.now(
        __import__('datetime').timezone.utc), '48949976114', 'success', 'About 71 percent\n#khabarminute', 'on',
        '', VIDEO, True, voice=VOICE, reel_lang='ne')
    assert allowed, why


def test_a_posted_entry_still_blocks_the_same_run():
    import datetime
    led = {'posts': [{'source_run': '48949976114', 'status': 'posted',
                      'at': datetime.datetime.now(datetime.timezone.utc).isoformat()}]}
    allowed, why = g.decide('auto', cfg3(), led, datetime.datetime.now(datetime.timezone.utc), '48949976114',
                            'success', 'About 71 percent\n#khabarminute', 'on', '', VIDEO, True, voice=VOICE,
                            reel_lang='ne')
    assert not allowed
    assert any('already posted' in w for w in why)


def test_a_missing_caption_refuses_instead_of_raising():
    import datetime
    allowed, why = g.decide('auto', cfg3(caption=None), {'posts': []},
                            datetime.datetime.now(datetime.timezone.utc), '1', 'success', None, 'on', '', VIDEO,
                            True, voice=VOICE, reel_lang='ne')
    assert not allowed
    assert any('caption' in w for w in why)


def test_a_channel_list_the_config_does_not_name_is_still_refused():
    import datetime
    allowed, why = g.decide('auto', cfg3(), {'posts': []}, datetime.datetime.now(datetime.timezone.utc), '1',
                            'success', 'About 71 percent\n#khabarminute', 'on', 'tiktok,facebook', VIDEO, True,
                            voice=VOICE, reel_lang='ne')
    assert allowed   # both are named in the config
    allowed, why = g.decide('auto', cfg3(), {'posts': []}, datetime.datetime.now(datetime.timezone.utc), '1',
                            'success', 'About 71 percent\n#khabarminute', 'on', 'instagram', VIDEO, True,
                            voice=VOICE, reel_lang='ne')
    assert not allowed
    assert any('does not name' in w for w in why)


# ------------------------------------------------------------------------------------------------ the poster

def poster(tmp_path, channels, services_ok=('tiktok', 'youtube', 'facebook')):
    """Run buffer_post.main() against a fake Buffer with the given channels connected."""
    (tmp_path / 'assets').mkdir()
    (tmp_path / 'assets/auto_post.json').write_text(json.dumps(cfg3()))
    (tmp_path / 'assets/posted_ledger.json').write_text(json.dumps({'posts': []}))
    (tmp_path / 'cap.txt').write_text('About 71 percent\n#khabarminute')
    calls = []

    def fake_gql(key, query, variables=None):
        if 'organizations' in query:
            return {'data': {'account': {'organizations': [{'id': 'o1'}]}}}
        if 'channels' in query:
            return {'data': {'channels': channels}}
        calls.append(variables['input'])
        # the channel id is the only per-service discriminator in the payload: every post carries tiktok metadata
        svc = {'t1': 'tiktok', 'y1': 'youtube', 'f1': 'facebook'}[variables['input']['channelId']]
        return {'data': {'createPost': {'post': {'id': 'post-' + svc}}}}

    env = {'BUFFER_API_KEY': 'k', 'VIDEO': 'v.mp4', 'VIDEO_URL': 'https://x/y.mp4', 'SOURCE_RUN': '555',
           'CAPTION_FILE': 'cap.txt'}
    cwd = os.getcwd()
    os.chdir(tmp_path)
    try:
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch.object(bp, 'check_url', lambda u, v: ''), \
             mock.patch.object(bp, 'gql', fake_gql), \
             mock.patch.object(bp, 'commit_ledger', lambda m: True):
            code = bp.main()
    finally:
        os.chdir(cwd)
    led = json.loads((tmp_path / 'assets/posted_ledger.json').read_text())['posts'][0]
    return code, calls, led


def test_a_missing_tiktok_does_not_stop_youtube_and_facebook(tmp_path):
    code, calls, led = poster(tmp_path, [{'id': 'y1', 'service': 'youtube'}, {'id': 'f1', 'service': 'facebook'}])
    assert code == 0
    assert sorted(c['service'] for c in led['channels'] if c.get('post_id')) == ['facebook', 'youtube']


def test_the_ledger_post_id_is_the_tiktok_row(tmp_path):
    code, calls, led = poster(tmp_path, [{'id': 't1', 'service': 'tiktok'}, {'id': 'y1', 'service': 'youtube'},
                                        {'id': 'f1', 'service': 'facebook'}])
    assert code == 0
    assert led['post_id'] == 'post-tiktok'


def test_one_channel_transport_error_does_not_abandon_the_others(tmp_path):
    (tmp_path / 'assets').mkdir()
    (tmp_path / 'assets/auto_post.json').write_text(json.dumps(cfg3()))
    (tmp_path / 'assets/posted_ledger.json').write_text(json.dumps({'posts': []}))
    (tmp_path / 'cap.txt').write_text('About 71 percent\n#khabarminute')
    sent = []

    def fake_gql(key, query, variables=None):
        if 'organizations' in query:
            return {'data': {'account': {'organizations': [{'id': 'o1'}]}}}
        if 'channels' in query:
            return {'data': {'channels': [{'id': 't1', 'service': 'tiktok'},
                                          {'id': 'y1', 'service': 'youtube'},
                                          {'id': 'f1', 'service': 'facebook'}]}}
        svc = {'t1': 'tiktok', 'y1': 'youtube', 'f1': 'facebook'}[variables['input']['channelId']]
        if svc == 'tiktok':
            raise TimeoutError('connection reset after the request was sent')
        sent.append(svc)
        return {'data': {'createPost': {'post': {'id': 'post-' + svc}}}}

    env = {'BUFFER_API_KEY': 'k', 'VIDEO': 'v.mp4', 'VIDEO_URL': 'https://x/y.mp4', 'SOURCE_RUN': '555',
           'CAPTION_FILE': 'cap.txt'}
    cwd = os.getcwd()
    os.chdir(tmp_path)
    try:
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch.object(bp, 'check_url', lambda u, v: ''), \
             mock.patch.object(bp, 'gql', fake_gql), \
             mock.patch.object(bp, 'commit_ledger', lambda m: True):
            code = bp.main()
    finally:
        os.chdir(cwd)
    # the two healthy channels still went, and the unknown one was never retried
    assert sorted(sent) == ['facebook', 'youtube']
    led = json.loads((tmp_path / 'assets/posted_ledger.json').read_text())['posts'][0]
    tiktok = [c for c in led['channels'] if c['service'] == 'tiktok'][0]
    assert 'unknown' in tiktok['note'] and not tiktok.get('post_id')
    assert code == 0


# ------------------------------------------------------------------------------------------------ the repair

LINES = [{'n': 1, 'text': 'गतलुङका ४० घरमा टिनको छानो', 'claims': ['c1'], 'emotion': 'flat', 'role': 'hook'},
         {'n': 2, 'text': 'अब सबै घर सुरक्षित छन्', 'claims': ['c2'], 'emotion': 'warm', 'role': 'key'},
         {'n': 3, 'text': 'काभ्रेको यो गाउँमा सहयोग पुग्यो', 'claims': ['c3'], 'emotion': 'warm', 'role': 'body'}]


def test_the_repair_may_not_rewrite_a_line_no_gate_refused():
    answer = [dict(l) for l in LINES]
    answer[0]['text'] = 'गतलुङका ४० घरमा टिनको छानो अब'      # line 1 was refused: allowed
    answer[2]['text'] = 'काभ्रेको यो गाउँमा ठूलो सहयोग पुग्यो'   # line 3 was not: refused
    fixed, why = pvr.apply(LINES, answer, may_change=[1])
    assert fixed is None
    assert 'line 3' in why and 'no gate refused' in why


def test_the_repair_may_not_add_a_number():
    answer = [dict(l) for l in LINES]
    answer[0]['text'] = 'गतलुङका ४५ घरमा टिनको छानो'
    fixed, why = pvr.apply(LINES, answer, may_change=[1])
    assert fixed is None
    assert 'added a number' in why


def test_the_repair_may_shorten_a_line_and_keep_the_others_byte_for_byte():
    answer = [dict(l) for l in LINES]
    answer[0]['text'] = 'गतलुङका ४० घरमा टिनको छानो'
    fixed, why = pvr.apply(LINES, answer, may_change=[1])
    assert why == '' and fixed == LINES


# ------------------------------------------------------------------------------------------------ nepali_ship

def test_a_broken_frozen_line_module_is_a_problem_not_a_pass():
    with mock.patch.dict(sys.modules, {'frozen_lines_ne': None}):
        problems = ns.problems(LINES)
    assert problems and 'could not run' in problems[0]


# ------------------------------------------------------------------------------------------------ the workflows

def test_the_tick_arms_its_successor_after_the_plan_step():
    text = (ROOT / '.github/workflows/khabar-brain-tick.yml').read_text()
    plan = text.index('id: plan')
    arm = text.index('arm-successor')
    sleep = text.index('chain_tick.py sleep')
    assert plan < arm < sleep, 'the arm step must read steps.plan.outputs.until, so it runs after plan and before sleep'


def test_auto_start_counts_posts_with_the_gates_own_counter():
    text = (ROOT / '.github/workflows/khabar-brain-auto-start.yml').read_text()
    assert 'buffer_gate.posts_today' in text
    assert "total_seconds() < 86400" not in text
