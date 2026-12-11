"""One band per language, one place, and a draft inside it passes while a draft outside it fails."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import word_band as wb  # noqa: E402


def test_the_bands_are_what_the_pipeline_already_enforced():
    assert wb.band("en") == (75, 95)
    assert wb.band("ne") == (65, 85)


def test_a_draft_inside_the_band_passes_and_one_outside_fails_for_both_languages():
    for lang in ("en", "ne"):
        lo, hi = wb.band(lang)
        assert wb.in_band(lo, lang) and wb.in_band(hi, lang)
        assert wb.in_band((lo + hi) // 2, lang)
        assert not wb.in_band(lo - 1, lang)
        assert not wb.in_band(hi + 1, lang)


def test_the_writers_target_sits_inside_its_own_band():
    for lang in ("en", "ne"):
        lo, hi = wb.band(lang)
        assert lo <= wb.target(lang) <= hi


def test_an_unknown_language_never_gets_a_wider_band():
    assert wb.band("xx") == wb.band("en")


def test_the_refusal_and_the_prompt_quote_the_same_numbers():
    for lang in ("en", "ne"):
        lo, hi = wb.band(lang)
        assert "%d-%d words" % (lo, hi) in wb.message(lo - 1, lang)
        assert "%d-%d words" % (lo, hi) in wb.prompt_line(lang)


def test_the_validator_and_its_prompt_read_the_band():
    """The two sites migrated first: the pre-voice validator and the length brief it sits beside."""
    import spoken_contract as sc  # noqa: PLC0415

    en_lo, en_hi = wb.band("en")
    assert wb.length_brief("en") in sc.LONG_CONTRACT
    errs = sc.check([{"text": " ".join(["word"] * (en_lo - 1))}], long_form=True)
    assert any("%d-%d words" % (en_lo, en_hi) in e for e in errs), errs
    assert not [e for e in sc.check([{"text": " ".join(["word"] * en_lo)}], long_form=True) if "words" in e]


def test_the_nepali_brief_carries_the_nepali_band_not_the_english_one():
    ne_lo, ne_hi = wb.band("ne")
    brief = wb.length_brief("ne", draft=(76, 80))
    assert "accepted range%d-%d words" % (ne_lo, ne_hi) in brief
    assert "accepted range75-95" not in brief


def test_the_supply_check_counts_distinct_propositions_not_claims():
    import topic_supply as ts  # noqa: PLC0415

    same = {"ledger": {"claims": [{"text": "wood frogs freeze solid in winter"},
                                  {"text": "wood frogs freeze solid in winter"}]}}
    assert ts.distinct_propositions(same) == 1
    six = {"ledger": {"claims": [{"text": t} for t in (
        "one two three", "four five six", "seven eight nine",
        "ten eleven twelve", "alpha beta gamma", "delta epsilon zeta")]}}
    assert ts.distinct_propositions(six) == 6
    assert ts.can_support(six)[0] is True
    assert ts.can_support(same)[0] is False
    assert ts.can_support(same)[1].startswith("S1 thin material")
