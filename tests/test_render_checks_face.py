"""The face panel must be settled in its first second (Claude review via main 2026-12-11).

The lipsync render ramps: the head arrives at a different size and slides into place, so frame 0 does not match the
face that holds for the rest of the reel. These tests pin the check that catches it.
"""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import render_checks as rc  # noqa: E402

pytest.importorskip("PIL")
from PIL import Image, ImageDraw  # noqa: E402

W, H = 270, 240


def _face(tmp_path, ramp):
    d = tmp_path / ("ramp" if ramp else "still")
    d.mkdir()
    for i in range(120):
        im = Image.new("RGB", (W, H), (120, 120, 120))
        dr = ImageDraw.Draw(im)
        # the head: a circle that arrives small and grows for the first 10 frames when ramp is set
        r = 40 + (i * 3 if ramp and i < 10 else 0)
        cx, cy = W // 2, H // 2
        dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(220, 200, 180))
        dr.rectangle([cx - 20, cy + 10, cx + 20, cy + 16], fill=(90, 30, 30))   # a fixed mouth bar
        im.save(d / ("f%02d.png" % i))
    out = tmp_path / ("face.mp4" if ramp else "still.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "30", "-i", str(d / "f%02d.png"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out)], check=True)
    return out


def test_a_ramping_first_second_fails(tmp_path):
    problems = rc.check_face_settle(_face(tmp_path, ramp=True), crop="270:240:0:0")
    assert problems and "not settled" in problems[0], problems


def test_a_still_face_passes(tmp_path):
    assert rc.check_face_settle(_face(tmp_path, ramp=False), crop="270:240:0:0") == []
