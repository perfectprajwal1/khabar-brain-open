"""The layering scene: the geometry stays inside the box, the volcano has a real crater notch, and a scene
carries no stroke.

GLM via main 2026-12-12: the old band read as a chart (straight band edges, one uniform zigzag, a flat fill,
symmetry, a baseline under everything). The rebuild is a scene, and two of its rules are cheap to guard here:
fills only (the white-stroke craft belongs to a standalone object like the arrow, where the stroke IS the
shape), and no shape wandering outside the 900x430 box.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TSX = (ROOT / "dev" / "thunder-top" / "PrimitiveDraw.tsx").read_text(encoding="utf-8")

START = TSX.index("    if (kind === 'layering') {")
END = TSX.index("    // cause: the connector is one cubic")
BLOCK = TSX[START:END]

W, H = 900, 430


def _points(path_d: str):
    return [(float(a), float(b)) for a, b in re.findall(r"(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)", path_d)]


def _path_string(name: str) -> str:
    m = re.search(name + r"\s*=\s*\n?\s*'([^']+)'", BLOCK)
    assert m, name
    return m.group(1)


def test_the_scene_has_its_three_ground_shapes():
    for name in ("backRidge", "nearRidge", "volcano"):
        pts = _points(_path_string(name))
        assert len(pts) >= 6, (name, pts)


def test_no_shape_leaves_the_box():
    for name in ("backRidge", "nearRidge", "volcano"):
        for x, y in _points(_path_string(name)):
            assert 0 <= x <= W, (name, x)
            assert 0 <= y <= H, (name, y)


def test_cloud_clumps_stay_inside_the_box():
    for x0, cy, w, h in re.findall(r"clump\((\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)", BLOCK):
        x0, cy, w, h = int(x0), int(cy), int(w), int(h)
        assert 0 <= x0 <= W and 0 <= x0 + w <= W, (x0, w)
        # the clump's lumps reach at most ~1.1 h above and ~0.66 h below its base line
        assert cy - 1.1 * h >= 0, (cy, h)
        assert cy + 0.66 * h <= H, (cy, h)


def test_the_volcano_has_a_crater_notch_not_a_point():
    pts = _points(_path_string("volcano"))
    ys = [y for _, y in pts]
    rim = min(ys)                      # the two summits
    lower = [y for y in ys if y > rim] # the notch floor and the base
    notch = sorted(lower)[0]
    assert notch > rim, "the notch must sit below the rim"
    assert notch - rim >= 30, (rim, notch)  # a real notch, not a 2px dent
    # the rim is a flat shoulder on each side (two points each), i.e. a crater between two summits
    assert ys.count(rim) == 4, ys


def test_a_scene_carries_no_stroke():
    # the drawing's own paths are filled; stroke is only allowed on masks and the standalone primitives
    for line in BLOCK.splitlines():
        if "stroke=" in line:
            assert "mask" in line.lower() or "Mask" in line, line


def test_ground_dissolves_instead_of_ending_on_a_line():
    assert "kbLayDissolve" in BLOCK
    assert "kbLayFade" in BLOCK
