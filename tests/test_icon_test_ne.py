"""The icon test (GLM item 5). pk 2026-12-11 via main."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import icon_test_ne as it  # noqa: E402


def test_frozen_sets_are_pinned_and_cover_the_concepts_we_use():
    assert set(it.FROZEN_NE) == {
        "ua-droplet", "ua-heart", "ua-clock", "ua-sun", "ua-moon", "ua-star", "ua-globe",
        "ua-cloud-lightning", "ua-wind", "ua-cloud-snow", "ua-thermometer", "ua-visibility",
        "ua-shield", "ua-zap",
    }
    for concept, toks in it.FROZEN_NE.items():
        assert toks and all(t == t.strip() for t in toks), concept


def test_a_nepali_token_in_the_narration_passes_and_the_anchor_is_that_word():
    scene = {"title": "यो कार्ड", "narration": "पानी बिना यो जीवन चल्दैन"}
    concept, anchor, why = it.choose(scene, taken=set(), recent=set())
    assert (concept, anchor, why) == ("ua-droplet", "पानी", "ok")


def test_anchor_in_the_headline_is_rejected():
    scene = {"title": "पानी बिना", "narration": "पानी बिना यो जीवन चल्दैन"}
    concept, anchor, why = it.choose(scene, taken=set(), recent=set())
    assert concept is None and "headline" in why


def test_a_concept_used_elsewhere_in_the_reel_is_rejected():
    scene = {"title": "यो कार्ड", "narration": "पानी बिना यो जीवन चल्दैन"}
    concept, _, why = it.choose(scene, taken={"ua-droplet"}, recent=set())
    assert concept is None and "another card" in why


def test_a_concept_used_in_a_recent_reel_is_rejected():
    scene = {"title": "यो कार्ड", "narration": "आँसु झर्छ"}
    concept, _, why = it.choose(scene, taken=set(), recent={"ua-droplet"})
    assert concept is None and "recent reel" in why


def test_no_frozen_token_means_no_icon():
    scene = {"title": "यो कार्ड", "narration": "ट्रयाप-ज कमिलाहरू मासु खान्छन्"}
    concept, _, why = it.choose(scene, taken=set(), recent=set())
    assert concept is None and "no frozen" in why


def test_english_narration_does_not_pass_the_nepali_test():
    # the whole point: the English alias table used to match here and produce icons on a Nepali reel
    scene = {"title": "The trap", "narration": "water and tears and hearts"}
    assert it.choose(scene, taken=set(), recent=set())[0] is None
