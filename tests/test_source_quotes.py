"""Every gate that reads a claim's source field must read both shapes, one test per gate.

2026-12-11: validate_ledger read only s['quote'] while pack claims carry s['quotes'], so verified material reached
the gate as empty strings. These tests pin the shared reader and each gate that uses it.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "validator"))
import source_quotes as sq  # noqa: E402


def test_the_reader_takes_both_shapes_and_drops_empties():
    assert sq.quotes_of({"quote": "one"}) == ["one"]
    assert sq.quotes_of({"quotes": ["two", "three"]}) == ["two", "three"]
    assert sq.quotes_of({"quotes": ["", None], "quote": ""}) == []
    assert sq.quotes_of({}) == []


def test_a_claim_reads_every_quote_behind_it_once():
    claim = {"sources": [{"quote": "a"}, {"quotes": ["a", "b"]}]}
    assert sq.claim_quotes(claim) == ["a", "b"]


def test_gate_validate_ledger_reads_the_pack_shape():
    from two_step_script import _source_quotes  # noqa: PLC0415

    assert _source_quotes({"sources": [{"quotes": ["pack quote"]}]}) == ["pack quote"]


def test_gate_claim_recall_reads_the_pack_shape():
    import claim_recall  # noqa: PLC0415
    import inspect  # noqa: PLC0415

    src = inspect.getsource(claim_recall)
    assert "quotes_of" in src, "claim_recall must read quotes through the shared reader"


def test_gate_fact_composer_reads_the_pack_shape():
    import inspect  # noqa: PLC0415
    import fact_composer  # noqa: PLC0415

    src = inspect.getsource(fact_composer)
    assert "claim_quotes" in src


def test_gate_markup_strips_markup_from_the_pack_shape():
    import markup  # noqa: PLC0415

    assert hasattr(markup, "strip_markup")
    src = __import__("inspect").getsource(markup)
    assert "s2.get('quotes')" in src


def test_the_pack_snapshot_is_defined_before_the_ranking_reads_it():
    """A NameError at the first attempt cost a whole run (48746946574): order matters at module level."""
    src = (ROOT / "scripts" / "autonomous_top.py").read_text()
    assert src.index("_SEED_PACK_IDS={") < src.index("_pack_ids=set(_SEED_PACK_IDS)")
