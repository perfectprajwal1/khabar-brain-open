"""The claims piece for the news path: two Nepali bodies -> a ledger, and what happens
when the two publishers word the same event differently."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import news_claims as nc

A = ("राष्ट्रिय प्रजातन्त्र पार्टी (राप्रपा) को आठौँ महाधिवेशन आजदेखि काठमाडौंको खुलामञ्चमा सुरु हुँदैछ । "
     "अध्यक्ष पदका लागि लिङ्देन र शाहीबीच प्रतिस्पर्धा हुनेछ ।")
B_SAME = ("राष्ट्रिय प्रजातन्त्र पार्टी (राप्रपा) को आठौँ महाधिवेशन आजदेखि काठमाडौंको खुलामञ्चमा सुरु हुँदैछ । "
          "महाधिवेशनको उद्घाटन बिहान गरिएको छ ।")
B_PARAPHRASE = ("राष्ट्रिय प्रजात्रन्त्र पार्टी (राप्रपा) को महाधिवेशन आजदेखि सुरू हुँदैछ। "
                "अध्यक्षका लागि दुई नेताबीच भिडन्त हुने भएको छ।")


def _src(text, pub, url):
    return {"publisher": pub, "url": url, "text": text}


def test_devanagari_tokenizes():
    # the production tokenizer answers [] for this, which is why the news path needs its own
    assert nc.tokens("राप्रपाको महाधिवेशन आजदेखि") == ["राप्रपाको", "महाधिवेशन", "आजदेखि"]


def test_numbers_survive_in_either_script():
    assert "८" in nc.tokens("८ बजे")
    assert "4.2" in nc.tokens("GDP 4.2%")


def test_same_wording_yields_a_claim_with_both_quotes():
    led = nc.build_ledger("राप्रपा महाधिवेशन", _src(A, "Onlinekhabar", "u1"), _src(B_SAME, "Setopati", "u2"))
    assert led["claims"], led
    c = led["claims"][0]
    assert len(c["sources"]) == 2
    assert [s["publisher"] for s in c["sources"]] == ["Onlinekhabar", "Setopati"]
    # the claim is a verbatim span of the quote it is attributed to
    assert c["text"] in c["sources"][0]["quote"]
    assert len(nc.tokens(c["text"])) >= nc.MIN_SPAN_TOKENS


def test_different_wording_yields_no_claim_and_says_how_close_it_came():
    led = nc.build_ledger("राप्रपा महाधिवेशन", _src(A, "Onlinekhabar", "u1"), _src(B_PARAPHRASE, "Setopati", "u2"))
    assert led["claims"] == []
    assert "refused" in led
    # the two do describe one event, and the report shows it instead of inventing a claim
    assert led["overlap_report"]["best_overlap"] >= 0.5


def test_empty_body_is_refused_not_crashed():
    led = nc.build_ledger("t", _src("", "a", "u1"), _src(B_SAME, "b", "u2"))
    assert led["claims"] == [] and "empty" in led["refused"]


def test_claim_text_is_never_invented():
    """Every claim must be a substring of the first publisher's body."""
    led = nc.build_ledger("t", _src(A, "a", "u1"), _src(B_SAME, "b", "u2"))
    for c in led["claims"]:
        assert c["text"] in A
