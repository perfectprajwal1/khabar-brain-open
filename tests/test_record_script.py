"""The measurement corpus: every successful build appends its scene list, once."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import record_script  # noqa: E402

TIMELINE = {"topic": "brine", "scenes": [
    {"kind": "icon", "kinetic_role": "hook", "title": "के समुद्रभित्र पनि ताल हुन्छन्?", "visual_intent": {"kind": "text"}},
    {"kind": "icon", "kinetic_role": "key", "title": "ब्राइन पुलको बीचमा ह्यालोक्लाइन हुन्छ।", "visual_intent": {"kind": "text"}},
]}


def test_a_line_carries_the_cards_and_the_language():
    entry = record_script.scene_line(TIMELINE, recorded_at="2026-12-11T00:00:00Z")
    assert entry["lang"] == "ne"
    assert [c["title"] for c in entry["cards"]] == [s["title"] for s in TIMELINE["scenes"]]
    assert entry["cards"][0]["role"] == "hook" and entry["cards"][0]["visual"] == "text"
    assert entry["topic"] == "brine"


def test_an_english_script_is_marked_english():
    en = {"topic": "x", "scenes": [{"kind": "icon", "title": "Why do ants snap?"}]}
    assert record_script.scene_line(en)["lang"] == "en"


def test_an_empty_timeline_records_nothing():
    assert record_script.scene_line({"scenes": []}) is None


def test_the_same_script_is_recorded_once(tmp_path, monkeypatch):
    hist = tmp_path / "history.jsonl"
    monkeypatch.setattr(record_script, "HISTORY", hist)
    tl = tmp_path / "timeline.json"
    tl.write_text(json.dumps(TIMELINE, ensure_ascii=False))
    monkeypatch.setattr(record_script, "TIMELINE", tl)

    assert record_script.main() == 0
    assert record_script.main() == 0
    lines = [l for l in hist.read_text().splitlines() if l.strip()]
    assert len(lines) == 1
    assert json.loads(lines[0])["lang"] == "ne"


def test_a_different_script_is_appended(tmp_path, monkeypatch):
    hist = tmp_path / "history.jsonl"
    monkeypatch.setattr(record_script, "HISTORY", hist)
    tl = tmp_path / "timeline.json"
    monkeypatch.setattr(record_script, "TIMELINE", tl)

    tl.write_text(json.dumps(TIMELINE, ensure_ascii=False))
    record_script.main()
    other = {"topic": "ant", "scenes": [{"kind": "icon", "title": "कमिलाले किन मुख बन्द गर्छ?"}]}
    tl.write_text(json.dumps(other, ensure_ascii=False))
    record_script.main()
    assert len([l for l in hist.read_text().splitlines() if l.strip()]) == 2
