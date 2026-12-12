"""The face-settle check only runs where there is a face panel (main 2026-12-12).

Run 48948407339 built a complete Nepali reel and the face-settle check failed the top-only render because the hook
headline rises by design. A check named for the face panel was measuring a render with no face in it.
"""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import render_checks

ffmpeg = pytest.mark.skipif(not shutil.which('ffmpeg'), reason='ffmpeg not installed')


def _make(path):
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=160x90:rate=10',
                    '-f', 'lavfi', '-i', 'sine=frequency=440', '-t', '4', '-pix_fmt', 'yuv420p', str(path)],
                   check=True)


@ffmpeg
def test_a_render_without_a_face_skips_the_face_settle_check(tmp_path, monkeypatch):
    vid = tmp_path / 'top.mp4'
    _make(vid)

    def boom(*a, **k):
        raise AssertionError('face-settle ran on a render with no face panel')

    monkeypatch.setattr(render_checks, 'check_face_settle', boom)
    problems = render_checks.run_all(vid, loudness=False, no_face=True)
    assert not [p for p in problems if p.startswith('face:')]


@ffmpeg
def test_a_render_with_a_face_still_faces_the_check(tmp_path, monkeypatch):
    vid = tmp_path / 'reel.mp4'
    _make(vid)
    monkeypatch.setattr(render_checks, 'check_face_settle', lambda *a, **k: ['not settled'])
    problems = render_checks.run_all(vid, loudness=False)
    assert 'face: not settled' in problems
