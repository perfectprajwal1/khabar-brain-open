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
