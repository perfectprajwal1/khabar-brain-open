"""The selection rules refuse more often than they fire, and that is the point."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import draw_primitive as dp  # noqa: E402


def _card(title, **over):
    base = {"id": "s1", "title": title}
    base.update(over)
    return base


def test_a_mechanism_line_is_refused_because_the_gate_is_parked():
    """main 2026-12-11: the gate reads as an equals sign at phone size, so it is parked, not selected. The
    trigger still matches, so the log can say why the card drew nothing."""
    name, why = dp.select(_card("यिनको मुख भित्रको मेकानिजमले बन्द भएर बस्छ।"))
    assert name is None
    assert why.startswith("R5 parked")
    assert "equals sign" in why


def test_a_line_with_no_trigger_stays_type_only():
    name, why = dp.select(_card("कमिलाले किन आफ्नो मुख"))
    assert name is None and why.startswith("R1")


def test_a_hedged_line_is_refused_even_with_a_trigger():
    name, why = dp.select(_card("यो बन्द हुन्छ भनिन्छ।"))
    assert name is None and why.startswith("R2")


def test_a_card_that_already_has_a_visual_is_refused():
    name, why = dp.select(_card("हामी बढ्दै जान्छौं।", stock_video={"src": "x.mp4"}))
    assert name is None and why.startswith("R3")


def test_the_same_primitive_twice_in_a_row_is_refused():
    name, why = dp.select(_card("हामी बढ्दै जान्छौं।"), prev_primitive="direction")
    assert name is None and why.startswith("R4")


def test_the_per_reel_cap_is_enforced():
    name, why = dp.select(_card("हामी बढ्दै जान्छौं।"), used={"direction": dp.MAX_PER_REEL})
    assert name is None and why.startswith("R4")


def test_a_hook_never_draws_a_primitive():
    name, why = dp.select(_card("हामी बढ्दै जान्छौं।"), kind="hook")
    assert name is None and why.startswith("R0")


def test_the_frozen_lists_hold_only_the_three_that_earned_their_place():
    assert set(dp.TRIGGERS) == {"gate", "direction", "cause"}
    assert dp.HEDGES


def test_sequence_is_gone_and_its_old_triggers_draw_nothing():
    # measured 0 honest out of 2: "सुनेपछि" and "महिनाको अन्तिम दिन" are ordinary words, not stages
    assert "sequence" not in dp.TRIGGERS
    assert dp.triggers_in("पहिले पानी तात्छ, त्यसपछि बाफ बन्छ") == []
    assert dp.select(_card("पहिले पानी तात्छ, त्यसपछि बाफ बन्छ।"))[0] is None


def test_count_is_gone_and_its_old_triggers_draw_nothing():
    # measured 0 honest out of 3: every hit was a vague quantifier, and a count drawing asserts a number
    assert "count" not in dp.TRIGGERS
    # the quantifier line, with no determination verb in it: "तोक्छ" now belongs to cause (main 2026-12-11),
    # so the count test has to be stated on a line that carries only the vague quantity
    assert dp.triggers_in("हरेक वर्ष धेरै परिवार अचम्म मान्छन्") == []
    assert dp.select(_card("हरेक वर्ष धेरै परिवार अचम्म मान्छन्।"))[0] is None


def test_a_stem_inside_a_longer_word_does_not_count():
    # measured on real scripts 2026-12-11: these three lines drew a latch or a sequence
    assert dp.triggers_in("यिनीहरूको मुख्य पहिचान नै ठुला खालका बङ्गारा।") == []
    assert dp.triggers_in("ब्राइन पुलको बीचमा हामीले ह्यालोक्लाइन देख्छौँ।") == []
    assert dp.triggers_in("आज म तपाईंलाई एउटा कथा सुनाउँछु जुन सुनेपछि अचम्ममा पर्नुहुनेछ") == []


def test_a_stem_still_matches_its_inflections_at_a_word_start():
    assert dp.triggers_in("यिनको मुख भित्रको मेकानिजमले लक भएर बस्छ") == ["gate"]
    assert dp.triggers_in("प्रयोग बढ्दै जाँदा महसुल दर पनि बढ्छ") == ["direction"]


def test_reversal_states_a_direction():
    # "उल्टो दिशामा घुम्छ" (spins in the opposite direction) is a direction statement; the corpus the list was
    # measured on had no reversal line, so the word was simply absent (venus reel, 2026-12-12).
    assert dp.triggers_in("नासा भन्छ, शुक्र अरू ग्रहभन्दा उल्टो दिशामा बिस्तारै घुम्छ।") == ["direction"]
    name, why = dp.select(_card("नासा भन्छ, शुक्र अरू ग्रहभन्दा उल्टो दिशामा बिस्तारै घुम्छ।"))
    assert (name, why) == ("direction", "ok")


def test_a_hedged_line_still_draws_nothing():
    # the venus line that states a cause also says "सबैभन्दा नजिकको" (the closest), so R2 refuses it
    line = "नासाका अनुसार शुक्रको आकार र बनोट पृथ्वीजस्तै छ। त्यसैले यसलाई पृथ्वीको दुष्ट जुम्ल्याहा पनि भनिन्छ।"
    assert dp.select(_card(line))[0] is None
