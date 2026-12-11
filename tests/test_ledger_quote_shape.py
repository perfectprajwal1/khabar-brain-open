"""A claim's quotes live under `quote` or `quotes`; the ledger gate must read whichever it is given.

2026-12-11: validate_ledger read only s['quote']. A pack claim carries s['quotes'], so the gate was handed empty
strings and refused verified material with a paraphrase error. Same gate, real quotes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "validator"))
from two_step_script import _source_quotes  # noqa: E402


def test_the_evidence_ledger_shape_is_read():
    assert _source_quotes({'sources': [{'quote': 'a sentence'}]}) == ['a sentence']


def test_the_pack_shape_is_read():
    assert _source_quotes({'sources': [{'quotes': ['one', 'two']}]}) == ['one', 'two']


def test_both_shapes_together_keep_every_quote():
    got = _source_quotes({'sources': [{'quote': 'a'}, {'quotes': ['b', 'c']}]})
    assert got == ['a', 'b', 'c']
