"""A caller that tries several stories needs pick()'s walk, not the raw feed items."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import news_feed as nf


def _item(pub, title, ts="2026-12-12T08:00:00+05:45"):
    return {"publisher": pub, "title": title, "url": "u/" + title[:10], "published": ts}


def test_candidates_only_returns_stories_two_publishers_carry():
    items = [
        _item("Onlinekhabar", "राप्रपाको महाधिवेशन आजदेखि सुरु हुँदैछ"),
        _item("Setopati", "राप्रपाको महाधिवेशन आजदेखि सुरु हुँदैछ"),
        _item("Onlinekhabar", "एक्लै एउटा समाचार जसको दोस्रो स्रोत छैन"),
    ]
    cands = nf.candidates(items)
    assert len(cands) == 1
    assert cands[0]["second"]["publisher"] == "Setopati"
    assert cands[0]["single_source"] is False


def test_pick_returns_the_first_candidate():
    items = [
        _item("Onlinekhabar", "राप्रपाको महाधिवेशन आजदेखि सुरु हुँदैछ"),
        _item("Setopati", "राप्रपाको महाधिवेशन आजदेखि सुरु हुँदैछ"),
    ]
    assert nf.pick(items)["title"] == nf.candidates(items)[0]["title"]


def test_no_candidate_leaves_pick_flagging_single_source():
    items = [_item("Onlinekhabar", "एक्लै एउटा समाचार जसको दोस्रो स्रोत छैन")]
    assert nf.candidates(items) == []
    assert nf.pick(items)["single_source"] is True
