"""The frame-ink check exists because a card shipped with its headline past the right edge (main 2026-12-11)."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import render_checks as rc  # noqa: E402

pytest.importorskip("PIL")
from PIL import Image, ImageDraw  # noqa: E402

W, H = 1080, 400


def _clip(tmp_path, ink_x, frames=6):
    d = tmp_path / ("f%d" % ink_x)
    d.mkdir()
    for i in range(frames):
        im = Image.new("RGB", (W, H), (58, 22, 26))
        ImageDraw.Draw(im).rectangle([60, 150, ink_x, 260], fill=(255, 255, 255))
        im.save(d / ("f%02d.png" % i))
    out = tmp_path / ("clip%d.mp4" % ink_x)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "10", "-i", str(d / "f%02d.png"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out)], check=True)
    return out


def test_ink_past_the_margin_fails(tmp_path):
    problems = rc.check_ink(_clip(tmp_path, 1050), max_x=1008, samples=6)
    assert problems and "1050" in problems[0], problems


def test_ink_inside_the_margin_passes(tmp_path):
    assert rc.check_ink(_clip(tmp_path, 900), max_x=1008, samples=6) == []


def test_ink_at_the_last_pixel_column_fails(tmp_path):
    assert rc.check_ink(_clip(tmp_path, W - 1), max_x=1008, samples=6)
