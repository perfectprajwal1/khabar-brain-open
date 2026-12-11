import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import place_primitives as pp  # noqa: E402


def _scene(i, title, role=None, **kw):
    s = {"id": "s%d" % i, "title": title, "kinetic_role": role}
    s.update(kw)
    return s


def test_a_trigger_line_draws_and_an_ordinary_line_does_not():
    scenes = [_scene(0, "हामी अगाडि बढ्छौं।"), _scene(1, "आकाश नीलो छ।")]
    log = pp.assign(scenes)
    assert scenes[0].get("primitive") == "direction"
    assert "primitive" not in scenes[1]
    assert log[1]["rule"].startswith("R1")


def test_a_hook_never_draws_even_with_a_trigger():
    scenes = [_scene(0, "हामी अगाडि बढ्छौं।", role="hook")]
    pp.assign(scenes)
    assert "primitive" not in scenes[0]


def test_the_same_primitive_is_not_drawn_twice_in_a_row():
    scenes = [_scene(0, "हामी अगाडि बढ्छौं।"), _scene(1, "संख्या बढ्छ।")]
    pp.assign(scenes)
    assert scenes[0].get("primitive") == "direction"
    assert "primitive" not in scenes[1]


def test_a_card_with_its_own_visual_is_refused():
    scenes = [_scene(0, "हामी अगाडि बढ्छौं।", sticker={"id": "x"})]
    pp.assign(scenes)
    assert "primitive" not in scenes[0]


def test_the_per_reel_cap_holds():
    scenes = [_scene(0, "हामी बढ्छौं।"), _scene(1, "गति बढ्छ।"), _scene(2, "फेरि बढ्छ।"), _scene(3, "अझ बढ्छ।")]
    pp.assign(scenes)
    assert sum(1 for s in scenes if s.get("primitive") == "direction") <= 2


def test_every_card_gets_a_log_row_with_a_test_number():
    scenes = [_scene(0, "हामी बढ्छौं।", role="hook"), _scene(1, "आकाश नीलो छ।")]
    log = pp.assign(scenes)
    assert len(log) == 2
    assert all(r["rule"] and r["rule"][0] == "R" for r in log)


def test_the_build_actually_calls_the_selector():
    """The selector is only worth anything if the normal build runs it. Guards against the call being dropped."""
    src = (Path(__file__).resolve().parent.parent / "scripts" / "new_story_top_prepare.py").read_text()
    assert "place_primitives.assign(t['scenes'])" in src
    assert "primitive_log.json" in src


def test_the_summary_names_the_drawn_and_the_refusing_tests():
    scenes = [_scene(0, "हामी बढ्छौं।"), _scene(1, "आकाश नीलो छ।")]
    text = pp.summarise(pp.assign(scenes))
    assert "1 of 2 cards drawn" in text
    assert "direction x1" in text
    assert "R1" in text
