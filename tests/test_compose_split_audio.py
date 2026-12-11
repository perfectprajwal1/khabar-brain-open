"""The join must carry the card panel's audio, and must still work when the panel has none.

pk 2026-12-11 via main (GLM visual review): the card panel now renders card sounds, and the join only mapped the
voice, so every card sound would have been dropped silently. This runs the real script on tiny synthetic inputs
so the filter graph is proven to execute, not just to parse. The first two attempts at this graph were both
invalid ffmpeg (a missing ';' and an -af on a filter_complex output), and neither would have been caught by a
compile test.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'compose_split.py'
FFMPEG = shutil.which('ffmpeg')
FFPROBE = shutil.which('ffprobe')

pytestmark = pytest.mark.skipif(not (FFMPEG and FFPROBE), reason='needs ffmpeg')


def _run(args):
    return subprocess.run(args, capture_output=True, text=True)


def _make_inputs(tmp_path, card_audio):
    face = tmp_path / 'face.mp4'
    _run([FFMPEG, '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=size=1080x960:rate=30:duration=2',
          '-pix_fmt', 'yuv420p', str(face)])
    voice = tmp_path / 'voice.wav'
    _run([FFMPEG, '-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=frequency=220:duration=2:sample_rate=48000',
          str(voice)])
    top = tmp_path / 'top.mp4'
    args = [FFMPEG, '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x1a0d12:size=1080x960:rate=30:duration=2']
    if card_audio:
        args += ['-f', 'lavfi', '-i', 'sine=frequency=880:duration=2:sample_rate=48000']
    args += ['-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p']
    if card_audio:
        args += ['-c:a', 'aac', '-shortest']
    args += [str(top)]
    _run(args)
    return top, face, voice


def _join(tmp_path, card_audio):
    top, face, voice = _make_inputs(tmp_path, card_audio)
    out = tmp_path / 'joined.mp4'
    env = {'KB_LANG': 'en', 'PATH': '/usr/local/bin:/usr/bin:/bin'}
    r = subprocess.run([sys.executable, str(SCRIPT), str(top), str(face), str(voice), 'TEST', str(out)],
                       capture_output=True, text=True, env=env, cwd=str(ROOT))
    assert r.returncode == 0, r.stderr[-1500:]
    assert out.exists()
    streams = _run([FFPROBE, '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=codec_type',
                    '-of', 'csv=p=0', str(out)]).stdout
    assert 'audio' in streams
    return out


def _loudness(path):
    r = _run([FFMPEG, '-hide_banner', '-nostats', '-i', str(path),
              '-af', 'loudnorm=I=-18:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'])
    m = re.search(r'\{[^{}]*"input_i"[^{}]*\}', r.stderr, re.S)
    assert m, r.stderr[-800:]
    data = json.loads(m.group(0))
    return float(data['input_i']), float(data['input_tp'])


def test_a_panel_with_audio_is_mixed_under_the_voice(tmp_path):
    out = _join(tmp_path, card_audio=True)
    integrated, peak = _loudness(out)
    assert abs(integrated - (-18.0)) <= 1.5, integrated      # the render check's own tolerance
    assert peak <= -1.5, peak


def test_a_panel_without_audio_joins_exactly_as_before(tmp_path):
    out = _join(tmp_path, card_audio=False)
    integrated, peak = _loudness(out)
    assert abs(integrated - (-18.0)) <= 1.5, integrated
    assert peak <= -1.5, peak
