"""The in-panel clip rules (GLM item 4). pk 2026-12-11 via main."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import panel_clip_plan as plan  # noqa: E402


def _tl(scenes, duration, words=()):
    return {"duration_s": duration, "scenes": scenes, "word_times": list(words)}


HOOK = {"id": "s0", "at_s": 0.0, "role": "hook", "narration": "hook line"}
CLOSE = {"id": "s9", "at_s": 10.0, "role": "close", "narration": "close line"}


def test_numbers_are_recognised_in_both_scripts():
    assert plan.is_number_word("94")
    assert plan.is_number_word("९४")
    assert plan.is_number_word("प्रतिशत")
    assert plan.is_number_word("hundred")
    assert not plan.is_number_word("mouth")
    assert not plan.is_number_word("")


def test_protected_windows_cover_entry_mid_and_numbers():
    scene = {"id": "s1", "at_s": 0.0}
    words = [{"text": "94", "start_s": 2.0, "end_s": 2.4}]
    wins = plan.protected_windows(scene, 0, 120, words)
    assert (0, plan.ENTRY_FRAMES) in wins
    assert (round(120 * plan.MID_AT), round(120 * plan.MID_AT) + plan.MID_FRAMES) in wins
    assert (60 - plan.PROTECT_FRAMES, 72 + plan.PROTECT_FRAMES) in wins


def test_longest_run_measures_the_gaps_between_protected_windows():
    assert plan.longest_run(100, [(0, 12), (45, 65)]) == (65, 35)
    assert plan.longest_run(100, []) == (0, 100)
    # overlapping windows merge rather than producing a phantom gap
    assert plan.longest_run(100, [(0, 30), (20, 40)]) == (40, 60)


def test_target_prefers_the_strange_part_then_the_last_body_card():
    import accent_stickers as acc
    body = [{"id": "s1", "at_s": 2.0, "narration": "plain body line"}]
    strange = {"id": "s2", "at_s": 6.0, "narration": "तर कथा यहीँ सकिँदैन।"}
    spans = plan.scene_spans(_tl([HOOK, body[0], strange, dict(CLOSE, at_s=9.0)], 12.0))
    target, why = plan.pick_target(spans)
    assert target[0]["id"] == "s2" and why == "strange-part card"
    spans = plan.scene_spans(_tl([HOOK, body[0], {"id": "s3", "at_s": 6.0, "narration": "second body"}, dict(CLOSE, at_s=9.0)], 12.0))
    target, why = plan.pick_target(spans)
    assert target[0]["id"] == "s3" and why == "last body card"
    # the hook and the close are never chosen
    spans = plan.scene_spans(_tl([HOOK, dict(CLOSE, at_s=2.0)], 4.0))
    assert plan.pick_target(spans)[0] is None


def test_clip_is_the_shorter_of_one_and_a_half_seconds_and_the_run():
    # 8 s card, one number at 3.0 s: runs are ~[12..78] and [110..240]; the first is 66 frames
    words = [{"text": "94", "start_s": 3.0, "end_s": 3.3}]
    tl = _tl([HOOK, {"id": "s1", "at_s": 2.0, "narration": "body"}, CLOSE], 12.0, words)
    out = plan.plan(tl)
    assert out["frames"] <= plan.MAX_CLIP_FRAMES == 45
    assert out["place"] == "panel_bottom"
    assert out["delay_frames"] + out["frames"] <= 240


def test_a_cramped_card_skips_with_a_reason_instead_of_a_flicker():
    # a 60-frame card is nearly all entry and mid event, so nothing is left to play in
    tl = _tl([HOOK, {"id": "s1", "at_s": 2.0, "narration": "short body"}, dict(CLOSE, at_s=4.0)], 4.5)
    out = plan.plan(tl)
    assert "skipped" in out and "< 21" in out["skipped"]


def test_the_real_ant_reel_skips_and_says_why():
    """Measured on a shipped reel's timeline: the strange-part card is 66 frames, so it has no room."""
    import json
    p = Path("/tmp/ant2/timeline.json")
    if not p.exists():
        return
    out = plan.plan(json.loads(p.read_text()))
    assert out.get("scene_id") == "s2" and "skipped" in out
