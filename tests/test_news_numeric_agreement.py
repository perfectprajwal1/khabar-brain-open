"""A numeric claim whose two publishers disagree on the surrounding numbers never becomes a claim.

Measured 2026-12-12: the Deuba-convention story cleared the local gate with 3 claims and then died in the build at
evidence C02, because the two publishers report different voter totals around the same 5,945 votes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import news_claims as nc

A = "नेपाली कांग्रेस देउवा समूहको महाधिवेशनमा ८ हजार १९८ मतदातामध्ये ५ हजार ९४५ मत खसेको छ।"
B = "देउवा समूहको महाधिवेशनमा १७ हजार मतदातामध्ये ५ हजार ९४५ मत खसेको छ।"


def test_a_numeric_span_whose_sources_disagree_on_numbers_is_dropped():
    led = nc.build_ledger("t", {"publisher": "a", "url": "u1", "text": A},
                          {"publisher": "b", "url": "u2", "text": B})
    for c in led["claims"]:
        assert not any(ch.isdigit() or ch in "०१२३४५६७८९" for ch in c["text"]), c["text"]


def test_a_numeric_span_whose_sources_agree_is_kept():
    q = "बाढीले ५ जिल्लामा क्षति पुर्याएको छ"
    led = nc.build_ledger("t", {"publisher": "a", "url": "u1", "text": q},
                          {"publisher": "b", "url": "u2", "text": q})
    assert led["claims"], led
    assert "५" in led["claims"][0]["text"]
