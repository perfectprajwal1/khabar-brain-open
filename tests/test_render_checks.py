import shutil
import subprocess
import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import render_checks
from render_checks import check_black, check_freeze, check_silence, check_loudness, check_glyphs

ffmpeg = pytest.mark.skipif(not shutil.which('ffmpeg'), reason='ffmpeg not installed')
fonttools = pytest.mark.skipif(not render_checks.__dict__.get('TTFont') and not __import__('importlib').util.find_spec('fontTools'), reason='fontTools not installed')


def _make(path, vf, af, dur=4):
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', vf, '-f', 'lavfi', '-i', af,
                    '-t', str(dur), '-pix_fmt', 'yuv420p', str(path)], check=True)


@ffmpeg
def test_black_detects_black_stretch(tmp_path):
    bad = tmp_path / 'black.mp4'
    _make(bad, 'color=black:size=160x90:rate=10', 'sine=frequency=440')
    assert check_black(bad)
    good = tmp_path / 'noise.mp4'
    _make(good, 'testsrc2=size=160x90:rate=10', 'sine=frequency=440')
    assert check_black(good) == []


@ffmpeg
def test_freeze_detects_frozen_stretch(tmp_path):
    frozen = tmp_path / 'frozen.mp4'
    _make(frozen, 'color=red:size=160x90:rate=5', 'sine=frequency=440', dur=4)
    assert check_freeze(frozen)
    moving = tmp_path / 'moving.mp4'
    _make(moving, 'testsrc2=size=160x90:rate=10', 'sine=frequency=440')
    assert check_freeze(moving) == []


@ffmpeg
def test_silence_detects_quiet_audio(tmp_path):
    silent = tmp_path / 'silent.mp4'
    _make(silent, 'testsrc2=size=160x90:rate=10', 'anullsrc=r=44100:cl=mono')
    assert check_silence(silent)
    voiced = tmp_path / 'voiced.mp4'
    _make(voiced, 'testsrc2=size=160x90:rate=10', 'sine=frequency=440')
    assert check_silence(voiced) == []


@ffmpeg
def test_loudness_measures_and_flags(tmp_path):
    quiet = tmp_path / 'quiet.mp4'
    _make(quiet, 'testsrc2=size=160x90:rate=10', 'sine=frequency=440,volume=0.01')
    assert any('LUFS' in p for p in check_loudness(quiet))
    norm = tmp_path / 'norm.mp4'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=160x90:rate=10',
                    '-f', 'lavfi', '-i', 'sine=frequency=440', '-t', '4', '-pix_fmt', 'yuv420p',
                    '-af', 'loudnorm=I=-18:TP=-1.5:LRA=11', str(norm)], check=True)
    assert check_loudness(norm) == []


@fonttools
def test_glyphs_flags_missing_codepoints(tmp_path):
    font = None
    for cand in ['/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']:
        if Path(cand).exists():
            font = cand
    if not font:
        pytest.skip('no DejaVu fixture font')
    assert check_glyphs('Hello world 123', font) == []
    assert check_glyphs('नेपाली क्याप्सन', font), 'DejaVuSans has no Devanagari'


@ffmpeg
def test_size_and_audio_presence(tmp_path):
    import render_checks as rc
    vid = tmp_path / 'v.mp4'
    _make(vid, 'testsrc2=size=160x90:rate=10', 'sine=frequency=440')
    assert rc.check_size(vid, '160x90') == []
    assert rc.check_size(vid, '1080x960'), 'wrong size must fail'
    assert rc.check_audio_present(vid) == []
    silent = tmp_path / 's.mp4'
    _make(silent, 'testsrc2=size=160x90:rate=10', 'anullsrc=r=44100:cl=mono')
    assert rc.check_audio_present(silent), 'silent file must fail audio presence'
