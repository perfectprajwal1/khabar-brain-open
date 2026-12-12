"""No posting slots, publish when ready, four a day on Nepal time, the fifth waits (main 2026-12-12).

pk, twice: "No time limit anytime can post" and "Remove time limit from buffer". These tests pin the behaviour main
asked to be exact about: immediate posting, the cap counted on the Nepal day, a fifth reel refused on the cap alone
and still queued for tomorrow rather than dropped.
"""
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'validator'))

import buffer_gate
import post_slots

TZ = datetime.timezone(datetime.timedelta(hours=5, minutes=45))
CFG = json.loads((ROOT / 'assets/auto_post.json').read_text(encoding='utf-8'))


def _cfg(**over):
    c = dict(CFG)
    c.update(over)
    return c


def test_immediate_mode_has_no_due_time():
    """None means shareNow: the reel is not queued and Buffer's own schedule never holds it."""
    now = datetime.datetime(2026, 12, 12, 8, 0, tzinfo=datetime.timezone.utc)
    assert post_slots.immediate(_cfg()) is True
    assert post_slots.resolve_due(_cfg(), {'posts': []}, now) is None


def test_the_config_is_four_a_day_and_no_slots():
    assert CFG['max_posts_per_day'] == 4
    assert CFG['post_mode'] == 'immediate'
    assert CFG['post_slots'] == []
    assert CFG['language'] == 'ne'
    assert CFG['ai_label'] == 'on'


def _decide(cfg, ledger, now):
    # the channels argument follows the config: the gate now checks the configured set (tiktok, youtube, facebook)
    return buffer_gate.decide('auto', cfg, ledger, now, '123456', 'success', 'क्याप्सन #khabarminute', 'on',
                              ','.join(cfg.get('channels') or []),
                             {'width': 1080, 'height': 1920, 'pix_fmt': 'yuv420p', 'duration': 35.0, 'bytes': 1000},
                             True, voice={'used': 'km', 'primary': 'km', 'fell_back': False}, reel_lang='ne')


def _posted(day, n, status='posted'):
    return [{'source_run': str(1000 + i), 'origin': str(2000 + i), 'status': status,
             'at': datetime.datetime(day.year, day.month, day.day, 9, 0, tzinfo=TZ).isoformat()} for i in range(n)]


def test_immediate_mode_is_not_refused_for_missing_slots():
    now = datetime.datetime(2026, 12, 12, 8, 0, tzinfo=datetime.timezone.utc)
    allowed, why = _decide(_cfg(), {'posts': []}, now)
    assert allowed, why


def test_four_in_the_day_pass_and_the_fifth_is_refused_on_the_cap_only():
    now = datetime.datetime(2026, 12, 12, 8, 0, tzinfo=datetime.timezone.utc)   # 13:45 NPT on the 12th
    day = now.astimezone(TZ)
    allowed, why = _decide(_cfg(), {'posts': _posted(day, 3)}, now)
    assert allowed, why
    allowed, why = _decide(_cfg(), {'posts': _posted(day, 4)}, now)
    assert not allowed
    assert buffer_gate.capped_only(why), why
    assert why == ['daily cap of 4 posts reached']


def test_the_cap_is_counted_on_the_nepal_day_not_utc():
    """Four posts at 23:30 NPT are yesterday's by UTC reckoning at 17:45Z, and still today's in Nepal."""
    late = datetime.datetime(2026, 12, 12, 18, 15, tzinfo=datetime.timezone.utc)   # 00:00 NPT on the 13th
    day = late.astimezone(TZ)                                                       # the 13th
    allowed, why = _decide(_cfg(), {'posts': _posted(day, 4)}, late)
    assert not allowed and buffer_gate.capped_only(why)
    # the same four posts one Nepal day earlier leave the 13th free
    allowed, why = _decide(_cfg(), {'posts': _posted(day - datetime.timedelta(days=1), 4)}, late)
    assert allowed, why


def test_a_capped_reel_is_never_dropped_and_never_a_posted_one(tmp_path):
    """The marker the collector reads: a cap-only refusal writes capped.json with the Nepal day it belongs to."""
    import os
    import shutil
    import subprocess

    if not shutil.which('ffmpeg'):
        return
    # buffer_gate.main() counts posts_today() with the REAL clock, so the seeded ledger has to sit on the real Nepal
    # day. With a fixed instant this test passed only until the Nepal day rolled over (it went red at 18:15Z on
    # 2026-12-12 and failed every run after that).
    day = datetime.datetime.now(TZ)
    (tmp_path / 'assets').mkdir()
    (tmp_path / 'reel').mkdir()
    (tmp_path / 'assets/auto_post.json').write_text(json.dumps(_cfg()), encoding='utf-8')
    (tmp_path / 'assets/posted_ledger.json').write_text(json.dumps({'posts': _posted(day, 4)}), encoding='utf-8')
    (tmp_path / 'reel/lang.json').write_text(json.dumps({'lang': 'ne'}), encoding='utf-8')
    (tmp_path / 'reel/tts-route.json').write_text(json.dumps({'used': 'km', 'primary': 'km', 'fell_back': False}),
                                                  encoding='utf-8')
    (tmp_path / 'reel/caption_post.txt').write_text('क्याप्सन #khabarminute', encoding='utf-8')
    video = tmp_path / 'reel/draft_reel.mp4'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=black:size=1080x1920:rate=10',
                    '-f', 'lavfi', '-i', 'sine=frequency=440', '-t', '3', '-pix_fmt', 'yuv420p', str(video)], check=True)
    out = tmp_path / 'out.txt'
    cwd = os.getcwd()
    os.chdir(tmp_path)
    saved = dict(os.environ)
    try:
        os.environ.update({'MODE': 'auto', 'SOURCE_RUN': '999999', 'SOURCE_CONCLUSION': 'success',
                           'CAPTION_FILE': 'reel/caption_post.txt', 'HAVE_KEY': 'yes', 'VIDEO': 'reel/draft_reel.mp4',
                           'GITHUB_OUTPUT': str(out), 'AI_LABEL': 'on',
                           'CHANNELS': ','.join(_cfg().get('channels') or [])})
        buffer_gate.main()
        capped = json.loads((tmp_path / 'capped.json').read_text(encoding='utf-8'))
        assert capped['source_run'] == '999999'
        assert capped['nepal_day'] == day.date().isoformat()
        assert 'capped=true' in out.read_text(encoding='utf-8')
        assert 'allowed=false' in out.read_text(encoding='utf-8')
    finally:
        os.chdir(cwd)
        os.environ.clear()
        os.environ.update(saved)


def test_the_collector_treats_a_cap_refusal_as_retryable():
    """The workflow text has to keep both halves: the cap does not spend an attempt, and it is retried next day."""
    s = (ROOT / '.github/workflows/khabar-brain-auto-collect.yml').read_text(encoding='utf-8')
    assert 'buffer-capped' in s
    assert 'capped_today' in s
    assert 'it waits for the next Nepal day' in s
    # the capped branch must skip before the attempt counter moves
    block = s.split('for rid in')[1].split('done')[0]
    capped_at = block.index('continue')
    assert block.index('attempts=$((attempts + 1))') > capped_at


def test_the_chain_clock_paces_instead_of_crashing_without_slots():
    """With no slots there is nothing to aim at; the tick must not raise on an empty slot list."""
    import chain_tick
    now = datetime.datetime(2026, 12, 12, 8, 0, tzinfo=datetime.timezone.utc)
    target = chain_tick.next_target(now, [], holds=[])
    assert target == now + datetime.timedelta(minutes=60)
