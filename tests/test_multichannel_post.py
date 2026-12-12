"""Every live channel gets the reel, and a dead one is skipped and named (main 2026-12-12).

pk connected the Facebook page and reconnected YouTube in Buffer himself. The gate and the payload builder used to
know exactly one channel, TikTok.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'validator'))

import buffer_gate
import buffer_post

CFG = json.loads((ROOT / 'assets/auto_post.json').read_text(encoding='utf-8'))

CHANNELS = [
    {'id': 'fb1', 'service': 'facebook', 'name': 'Khabar Minute', 'isDisconnected': False, 'isLocked': False},
    {'id': 'yt1', 'service': 'youtube', 'name': 'Khabar Minute', 'isDisconnected': False, 'isLocked': False},
    {'id': 'tt1', 'service': 'tiktok', 'name': 'khabarminute', 'isDisconnected': False, 'isLocked': False},
]


def test_the_config_asks_for_all_three():
    assert CFG['channels'] == ['tiktok', 'youtube', 'facebook']
    assert buffer_post.wanted_channels(CFG) == ['tiktok', 'youtube', 'facebook']


def test_every_live_channel_is_a_target():
    live, skipped = buffer_post.live_targets(CHANNELS, buffer_post.wanted_channels(CFG))
    assert [t['service'] for t in live] == ['tiktok', 'youtube', 'facebook']
    assert skipped == []


def test_a_disconnected_channel_is_skipped_and_named_not_fatal():
    chans = [dict(c) for c in CHANNELS]
    chans[1]['isDisconnected'] = True      # youtube drops
    live, skipped = buffer_post.live_targets(chans, buffer_post.wanted_channels(CFG))
    assert [t['service'] for t in live] == ['tiktok', 'facebook']
    assert skipped == [{'service': 'youtube', 'why': 'connected but disconnected or locked in Buffer'}]


def test_a_missing_channel_is_skipped_and_named():
    chans = [c for c in CHANNELS if c['service'] != 'facebook']
    live, skipped = buffer_post.live_targets(chans, buffer_post.wanted_channels(CFG))
    assert [t['service'] for t in live] == ['tiktok', 'youtube']
    assert skipped == [{'service': 'facebook', 'why': 'not connected in Buffer'}]


def test_two_channels_for_one_service_is_a_skip_not_a_guess():
    chans = CHANNELS + [{'id': 'fb2', 'service': 'facebook', 'name': 'Other page',
                         'isDisconnected': False, 'isLocked': False}]
    live, skipped = buffer_post.live_targets(chans, buffer_post.wanted_channels(CFG))
    assert 'facebook' not in [t['service'] for t in live]
    assert skipped[0]['service'] == 'facebook' and 'refusing to guess' in skipped[0]['why']


def test_youtube_payload_carries_the_title_and_the_others_do_not():
    yt = buffer_post.build_input('yt1', 'क्याप्सन #khabarminute', 'https://x/y.mp4', ai_label='on',
                                 service='youtube', title='गत्लाङका घरमा जस्तापाता छाना')
    assert yt['metadata']['youtube']['title'] == 'गत्लाङका घरमा जस्तापाता छाना'
    assert yt['text'] == 'क्याप्सन #khabarminute'          # the caption is the description
    tt = buffer_post.build_input('tt1', 'क्याप्सन #khabarminute', 'https://x/y.mp4', ai_label='on', service='tiktok')
    assert 'youtube' not in tt['metadata']
    assert tt['metadata']['tiktok'] == {'isAiGenerated': True}


def test_the_title_is_the_story_headline_and_never_invented(tmp_path):
    tf = tmp_path / 'title.txt'
    tf.write_text('गत्लाङका घरमा जस्तापाता छाना, फेरियो ब्ल्याक भिलेजको पुरानो रूप\n', encoding='utf-8')
    got = buffer_post.youtube_title(str(tf), 'क्याप्शन')
    assert got.startswith('गत्लाङका घरमा')
    assert '\n' not in got
    # no title file: fall back to the caption's first line, still nothing invented
    assert buffer_post.youtube_title(str(tmp_path / 'missing.txt'), 'first line\nsecond') == 'first line'


def test_the_gate_accepts_the_three_channels_and_refuses_an_unknown_one():
    import datetime
    now = datetime.datetime(2026, 12, 12, 8, 0, tzinfo=datetime.timezone.utc)
    video = {'width': 1080, 'height': 1920, 'pix_fmt': 'yuv420p', 'duration': 35.0, 'bytes': 1000}
    common = dict(voice={'used': 'km', 'primary': 'km', 'fell_back': False}, reel_lang='ne')
    # the caption's first line must be Nepali when the config requires a Nepali reel (2026-12-12, audit)
    ok, why = buffer_gate.decide('auto', CFG, {'posts': []}, now, '123456', 'success',
                                 'गत्लाङका घरमा जस्तापाता छाना #khabarminute', 'on',
                                 'tiktok,youtube,facebook', video, True, **common)
    assert ok, why
    bad = dict(CFG)
    bad['channels'] = ['tiktok', 'threads']
    ok, why = buffer_gate.decide('auto', bad, {'posts': []}, now, '123456', 'success',
                                 'गत्लाङका घरमा जस्तापाता छाना #khabarminute', 'on',
                                 'tiktok,youtube,facebook', video, True, **common)
    assert not ok
    assert any('unknown channel' in w for w in why)


def test_make_caption_writes_the_youtube_title(tmp_path):
    import subprocess
    story = tmp_path / 'story'
    story.mkdir()
    (story / 'script.json').write_text(json.dumps({'lines': [
        {'n': 1, 'text': 'गत्लाङ गाउँको पुरानो पहिचान किन हराउँदै छ?', 'role': 'hook'}]}), encoding='utf-8')
    (story / 'research.json').write_text(json.dumps({'topic': 'गत्लाङका घरमा जस्तापाता छाना, फेरियो ब्ल्याक भिलेजको रूप',
                                                     'claims': []}), encoding='utf-8')
    subprocess.run([sys.executable, str(ROOT / 'scripts/make_caption.py'), str(story)], check=True,
                   capture_output=True)
    title = (story / 'title.txt').read_text(encoding='utf-8').strip()
    # main 2026-12-12: the title is the hook the reel opens with, not the research topic
    assert title.startswith('गत्लाङ गाउँको')
    assert '\n' not in title
    assert (story / 'caption_post.txt').read_text(encoding='utf-8').strip()
