"""Write the primitive field onto every card of a scene list, unattended, inside the normal build.

main 2026-12-11: the drawing must be chosen by the system for every card, not hand-set in a lab. This module is
the only place that decision is made. It walks the cards in order so the per-reel cap and the "not twice in a row"
rule see the real sequence, and it records the rule that refused each card, so a type-only card is explainable.

No human input, no extra build step: new_story_top_prepare.py calls assign() before the timeline is written.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import draw_primitive as dp  # noqa: E402

# A scene already carrying one of these has a visual of its own, so a drawing would be a second one.
VISUAL_KEYS = ("sticker", "card_video", "clip", "stock_video", "fact_graphic", "art")


def card_kind(scene: dict) -> str:
    """The selection kind of a card: a hook never draws, the last card is a close, the rest are body."""
    role = scene.get("kinetic_role")
    if role == "hook":
        return "hook"
    if role == "final":
        return "close"
    return "body"


def _card_view(scene: dict) -> dict:
    """The dict draw_primitive.select expects, with the scene's own visual flags folded into `art`."""
    view = {"title": scene.get("title") or ""}
    if any(scene.get(k) for k in VISUAL_KEYS):
        view["art"] = True
    return view


def assign(scenes: list[dict]) -> list[dict]:
    """Set scene['primitive'] where the rules allow one, and return one log row per card.

    Every card gets a row. `rule` is the test number that decided it ("ok" when a drawing was chosen), which is
    what makes a type-only card explainable after the fact.
    """
    prev: str | None = None
    used: dict[str, int] = {}
    log: list[dict] = []
    for scene in scenes:
        kind = card_kind(scene)
        name, why = dp.select(_card_view(scene), prev_primitive=prev, used=used, kind=kind)
        if name:
            scene["primitive"] = name
            used[name] = used.get(name, 0) + 1
            prev = name
        else:
            scene.pop("primitive", None)
        log.append({"id": scene.get("id"), "kind": kind, "primitive": name, "rule": why})
    return log


def summarise(log: list[dict]) -> str:
    drawn = [r for r in log if r["primitive"]]
    counts: dict[str, int] = {}
    for r in drawn:
        counts[r["primitive"]] = counts.get(r["primitive"], 0) + 1
    drawn_txt = ", ".join(f"{k} x{v}" for k, v in sorted(counts.items())) or "none"
    refused = [f"{r['id']}:{r['rule'].split(':')[0]}" for r in log if not r["primitive"]]
    return (f"Primitives: {len(drawn)} of {len(log)} cards drawn ({drawn_txt})"
            + (f"; refused {' '.join(refused)}" if refused else ""))
