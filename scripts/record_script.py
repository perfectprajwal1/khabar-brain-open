"""Record the scene list of every successful build, so the trigger matcher can be
measured against real scripts instead of the four that happened to be left on a machine.

One JSON line per build: topic, language, and each card's kind, role, title and visual.
No video, no audio, a few KB. Deduped by the scene list itself, so a re-render of the
same script does not add a second line. CI artifacts expire after a day and the run logs
do not print the script, which is why the first measurement had 4 scripts to work with.

KB_TIMELINE_JSON and KB_SCRIPTS_HISTORY exist so the test does not touch the real file.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIMELINE = Path(os.environ.get("KB_TIMELINE_JSON", str(ROOT / "new-story" / "timeline.json")))
HISTORY = Path(os.environ.get("KB_SCRIPTS_HISTORY", str(ROOT / "assets" / "scripts_history.jsonl")))

DEVANAGARI = ("\u0900", "\u097f")


def scene_line(timeline: dict, recorded_at: str | None = None) -> dict | None:
    scenes = timeline.get("scenes") or []
    cards = [{"kind": s.get("kind"),
              "role": s.get("kinetic_role"),
              "title": s.get("title") or "",
              "visual": (s.get("visual_intent") or {}).get("kind") or s.get("kind"),
              # what the selector drew, or None: coverage of the primitive layer is measured off this field
              "primitive": s.get("primitive")} for s in scenes]
    if not cards:
        return None
    ident = hashlib.sha256(json.dumps([[c["kind"], c["title"]] for c in cards],
                                      ensure_ascii=False).encode()).hexdigest()[:16]
    text = " ".join(c["title"] for c in cards)
    lang = "ne" if any(DEVANAGARI[0] <= ch <= DEVANAGARI[1] for ch in text) else "en"
    return {"id": ident,
            "topic": timeline.get("topic"),
            "lang": lang,
            "recorded_at": recorded_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "cards": cards}


def already_recorded(ident: str, history: Path) -> bool:
    if not history.exists():
        return False
    for line in history.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            if json.loads(line).get("id") == ident:
                return True
        except json.JSONDecodeError:
            continue
    return False


def main() -> int:
    if not TIMELINE.exists():
        print("no %s; nothing to record" % TIMELINE)
        return 0
    entry = scene_line(json.loads(TIMELINE.read_text()))
    if entry is None:
        print("timeline has no scenes; nothing to record")
        return 0
    if already_recorded(entry["id"], HISTORY):
        print("%s already recorded; no change" % entry["id"])
        return 0
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    with HISTORY.open("a") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print("recorded %s (%s, %d cards)" % (entry["id"], entry["lang"], len(entry["cards"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
