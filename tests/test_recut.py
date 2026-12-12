"""A re-cut is a different edit, and the same edit never holds two slots (main, 2026-12-12)."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import recut


@pytest.fixture(scope='module')
def reel(tmp_path_factory):
    if not recut.have_ffmpeg():
        pytest.skip('ffmpeg not installed')
    d = tmp_path_factory.mktemp('reel')
    src = d / 'reel.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=size=1080x1920:rate=30:duration=3',
                    '-f', 'lavfi', '-i', 'sine=frequency=440:duration=3', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                    '-c:a', 'aac', '-shortest', str(src)], check=True)
    return src, d


def test_two_recuts_are_different_edits_and_neither_is_the_source(reel):
    src, d = reel
    made = recut.make(src, d / 'out')
    assert len(made) == 2
    assert len({m['signature'] for m in made} | {recut.signature(src)}) == 3
    assert len({m['edit_signature'] for m in made}) == 2


def test_a_recut_keeps_the_voice_and_the_shape(reel):
    src, d = reel
    out = Path(recut.make(src, d / 'out2', names=['punch-warm'])[0]['path'])
    probe = subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height',
                                     '-of', 'csv=p=0', str(out)], text=True)
    assert '1080,1920' in probe
    assert 'audio' in probe


def test_the_same_edit_cannot_hold_two_slots(reel):
    src, d = reel
    made = recut.make(src, d / 'out3', names=['punch-cool'])[0]
    assert recut.already_booked(made['edit_signature'], {'posts': [{'edit_signature': made['edit_signature']}]})
    assert not recut.already_booked('punch-cool:deadbeef', {'posts': []})
