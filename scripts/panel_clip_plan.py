"""Decide whether one stock clip may sit in the panel, and for how long.

pk 2026-12-11 via main (GLM visual review), item 4. The rules, in the order they bite:

* One in-panel clip per reel. Two clips read as a slideshow and fight the face.
* The card is the strange-part card if the reel has one, otherwise the last body card. Never the hook, never
  the close: the hook is where the face and the title have to land alone, and the close is where the ask is.
* Inside that card, the clip may only occupy a run with nothing else happening in it: 12 frames either side of
  any spoken number or claim, the card's entry pop, and its mid-card event are all protected.
* The longest unprotected run must be at least 21 frames, and the clip is the shorter of the candidate clip,
  1.5 s, and that run. A clip squeezed into 15 frames is a flicker, not footage.
* No clip is the expected outcome for most reels, and a skip is recorded with its reason rather than passing
  silently.

Limitation, deliberate: "claims" are protected when they carry a number or a Nepali number word. A claim with
no number in it ("the strongest bite in the animal kingdom") is not detectable here, so it is not protected.
"""
from __future__ import annotations

import re

FPS = 30
PROTECT_FRAMES = 12
ENTRY_FRAMES = 12
MID_AT = 0.45
MID_FRAMES = 20
MIN_RUN_FRAMES = 21
MAX_CLIP_FRAMES = 45  # 1.5 s at 30 fps

NUMBER_WORDS = {
    "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "hundred", "thousand", "million", "billion", "percent",
    "एक", "दुई", "तीन", "चार", "पाँच", "पांच", "छ", "सात", "आठ", "नौ", "दस",
    "सय", "हजार", "लाख", "करोड", "प्रतिशत",
}
_DIGITS = re.compile(r"[0-9०-१२३४५६७८९]")


def is_number_word(text: str) -> bool:
    t = (text or "").strip()
    if not t:
        return False
    if _DIGITS.search(t):
        return True
    return t.strip("।,.!?\"'()") in NUMBER_WORDS


def scene_spans(timeline: dict, fps: int = FPS) -> list[tuple[dict, int, int]]:
    """(scene, start_frame, end_frame) for every scene, from at_s and the next scene's at_s."""
    scenes = sorted(timeline.get("scenes", []), key=lambda s: float(s.get("at_s", 0)))
    total = round(float(timeline.get("duration_s", 0)) * fps)
    out = []
    for i, s in enumerate(scenes):
        start = round(float(s.get("at_s", 0)) * fps)
        end = round(float(scenes[i + 1]["at_s"]) * fps) if i + 1 < len(scenes) else total
        out.append((s, start, max(start + 1, end)))
    return out


def protected_windows(scene: dict, start: int, end: int, word_times: list[dict], fps: int = FPS) -> list[tuple[int, int]]:
    """Scene-local frame windows where a clip must not sit."""
    live = end - start
    wins = [(0, min(ENTRY_FRAMES, live))]
    mid = round(live * MID_AT)
    wins.append((mid, min(mid + MID_FRAMES, live)))
    for w in word_times or []:
        if not is_number_word(w.get("text", "")):
            continue
        ws = round(float(w.get("start_s", 0)) * fps) - start
        we = round(float(w.get("end_s", w.get("start_s", 0))) * fps) - start
        if we < 0 or ws > live:
            continue
        wins.append((max(0, ws - PROTECT_FRAMES), min(live, we + PROTECT_FRAMES)))
    return wins


def longest_run(live: int, windows: list[tuple[int, int]]) -> tuple[int, int]:
    """Longest unprotected (start, length) inside [0, live)."""
    merged: list[list[int]] = []
    for a, b in sorted(windows):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    best = (0, 0)
    cursor = 0
    for a, b in merged:
        if a - cursor > best[1]:
            best = (cursor, a - cursor)
        cursor = max(cursor, b)
    if live - cursor > best[1]:
        best = (cursor, live - cursor)
    return best


def pick_target(spans: list[tuple[dict, int, int]]) -> tuple[dict | None, str]:
    """The strange-part card, else the last body card. Never the hook or the close."""
    if not spans:
        return None, "no scenes"
    body = [(s, a, b) for i, (s, a, b) in enumerate(spans) if 0 < i < len(spans) - 1]
    if not body:
        return None, "no body cards between hook and close"
    try:
        from accent_stickers import carries_fixed_line  # local import: same strange-part definition as accents
    except Exception:  # pragma: no cover - the module is in the same package directory
        carries_fixed_line = lambda s: False
    for s, a, b in body:
        if carries_fixed_line(s):
            return (s, a, b), "strange-part card"
    return body[-1], "last body card"


def plan(timeline: dict, fps: int = FPS, candidate_frames: int | None = None) -> dict:
    """{'scene_id', 'start_frame', 'frames', 'place'} or {'skipped': reason}."""
    spans = scene_spans(timeline, fps)
    target, why = pick_target(spans)
    if target is None:
        return {"skipped": why}
    scene, start, end = target
    live = end - start
    run_start, run_len = longest_run(live, protected_windows(scene, start, end, timeline.get("word_times", []), fps))
    if run_len < MIN_RUN_FRAMES:
        return {"skipped": f"longest unprotected run {run_len} frames < {MIN_RUN_FRAMES}", "scene_id": scene.get("id")}
    frames = min(candidate_frames or MAX_CLIP_FRAMES, MAX_CLIP_FRAMES, run_len)
    return {
        "scene_id": scene.get("id"),
        "target": why,
        "start_frame": start + run_start,
        "delay_frames": run_start,
        "frames": frames,
        "place": "panel_bottom",
    }
