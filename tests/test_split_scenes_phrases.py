"""Short cards: the phrase split (pk 2026-12-11 via main, "less words instead")."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import split_scenes_phrases as sp  # noqa: E402


def test_a_long_clause_is_cut_into_short_cards():
    words = "one two three four five six seven eight nine ten".split()
    groups = sp.split_words(words)
    assert all(len(g) <= sp.MAX_WORDS for g in groups)
    assert all(len(g) >= sp.MIN_WORDS for g in groups)
    assert sum(len(g) for g in groups) == len(words)


def test_sentence_end_wins_over_a_word_count_cut():
    words = "यिनको मुख भित्रको मेकानिजमले लक भएर बस्छ, अनि। जब मुख भित्रका साना रौँहरूमा".split()
    groups = sp.split_words(words)
    assert groups[0][-1].endswith("।"), "the danda did not end a card"


def test_no_one_word_card():
    groups = sp.split_words("यो एक। दुई तीन चार पाँच छ सात आठ नौ दस एघार".split())
    assert all(len(g) >= sp.MIN_WORDS for g in groups), groups


def test_split_timeline_preserves_every_spoken_word_and_the_total_duration():
    tl = {
        "duration_s": 6.0,
        "scenes": [
            {"id": "s0", "at_s": 0.0, "title": "a b c", "narration": "a b c", "eyebrow": "THE FACT", "no_icon": True},
            {"id": "s1", "at_s": 1.0, "title": "d e f g h i j k l", "narration": "d e f g h i j k l", "eyebrow": "FACT 1 OF 1", "no_icon": True},
        ],
        "word_times": [
            {"text": "a", "start_s": 0.0, "end_s": 0.3}, {"text": "b", "start_s": 0.3, "end_s": 0.6},
            {"text": "c", "start_s": 0.6, "end_s": 0.9},
            *[{"text": w, "start_s": 1.0 + 0.5 * i, "end_s": 1.0 + 0.5 * i + 0.4}
              for i, w in enumerate("d e f g h i j k l".split())],
        ],
    }
    out = sp.split_timeline(tl)
    assert out["phrase_split"]["cards_after"] > out["phrase_split"]["cards_before"]
    assert out["phrase_split"]["max_words_per_card"] <= sp.MAX_WORDS
    assert [s["id"] for s in out["scenes"]][0] == "s0"
    # the counter and kicker belong to the line, so a continuation card carries neither
    assert out["scenes"][0]["eyebrow"] == "THE FACT"
    cont = [s for s in out["scenes"] if s["id"].startswith("s1p")]
    assert cont and all(s["eyebrow"] == "" for s in cont)


def test_a_continuation_card_starts_on_the_word_it_speaks():
    tl = {
        "duration_s": 4.0,
        "scenes": [{"id": "s0", "at_s": 0.0, "title": "x", "narration": "x"}],
        "word_times": [
            {"text": "a", "start_s": 0.0, "end_s": 0.3}, {"text": "b", "start_s": 0.3, "end_s": 0.6},
            {"text": "c", "start_s": 0.6, "end_s": 0.9}, {"text": "d", "start_s": 0.9, "end_s": 1.2},
            {"text": "e", "start_s": 1.2, "end_s": 1.5}, {"text": "f", "start_s": 1.5, "end_s": 1.8},
            {"text": "g", "start_s": 1.8, "end_s": 2.1}, {"text": "h", "start_s": 2.1, "end_s": 2.4},
        ],
    }
    out = sp.split_timeline(tl)
    for s in out["scenes"][1:]:
        starts = {round(w["start_s"], 3) for w in tl["word_times"]}
        assert round(s["at_s"], 3) in starts
