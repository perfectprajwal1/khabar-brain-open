"""The evidence gate reads Devanagari now. Three things must hold, and this file is the proof.

1. English behaves exactly as before, test for test.
2. Known-bad Nepali pairs still refuse, including the two closest sentences from the
   2026-12-12 story that say the same thing in different words.
3. Numbers, negation and the verbatim requirement still bite in Devanagari.

Before the change the gate was not strict on Nepali, it was blind: tokens() matched
[a-z]+|\\d+ only, so every Nepali claim answered 'Empty claim' and was refused before its
content was read.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import strict_evidence as se

# ---------------------------------------------------------------------------
# 1. English unchanged
# ---------------------------------------------------------------------------

_OLD_RE = re.compile(r"[a-z]+(?:'[a-z]+)?|\d+(?:\.\d+)?")


def _old_tokens(text):
    """The tokenizer exactly as it stood before the Devanagari change."""
    return _OLD_RE.findall(text.lower().replace("\u2019", "'"))


ENGLISH_EDGE_CASES = [
    "The onion releases an enzyme when it is cut.",
    "Don't eat 3.5 grams of it.",
    "Mount Everest is 8,848.86 metres tall.",
    "It\u2019s 40\u00b0C, or 104 percent of the record.",
    "NASA said the crater is 1.2 km wide, 3 km deep.",
    "no change: 2026-12-12",
    "",
    "   ",
]


def _english_strings_from_pack():
    pack = ROOT / "assets" / "facts" / "fact_pack.json"
    if not pack.exists():
        return []
    out = []

    def walk(v):
        if isinstance(v, str):
            out.append(v)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)

    walk(json.loads(pack.read_text(encoding="utf-8")))
    return out


_DEVANAGARI = re.compile(r"[\u0900-\u097F]")


def test_english_tokenization_is_byte_identical_to_before():
    """Every rule in the gate is a pure function of tokens(), so identical tokens mean
    identical verdicts. The only strings that may tokenize differently are the ones that
    contain Devanagari, and those are the point of the change."""
    corpus = ENGLISH_EDGE_CASES + [s for s in _english_strings_from_pack() if not _DEVANAGARI.search(s)]
    assert len(corpus) > 1000, len(corpus)
    for text in corpus:
        assert se.tokens(text) == _old_tokens(text), text


def test_only_devanagari_strings_tokenize_differently_in_the_pack():
    changed = [s for s in _english_strings_from_pack() if se.tokens(s) != _old_tokens(s)]
    assert changed, "expected the pack's Nepali labels to gain tokens"
    assert all(_DEVANAGARI.search(s) for s in changed), changed


def test_english_accept_and_refuse_are_unchanged():
    """Verdicts measured on the pre-change module, pinned here so a future tokenizer
    change cannot quietly move them."""
    good = "the onion releases an enzyme when it is cut"
    q1 = "The onion releases an enzyme called lachrymatory factor when it is cut."
    q2 = "When you cut an onion, it releases an enzyme."
    assert se.full_quote_support(good, [q1, q2], min_quotes=2) == [
        "source1: full ordered action/proposition unsupported; requires review",
        "source2: full ordered action/proposition unsupported; requires review"]
    assert se.full_quote_support_paraphrase(good, [q1, q2], min_quotes=2, allow_reorder=True) == []
    assert se.full_quote_support(good, [q1], min_quotes=2)[-1] == (
        "2 full-proposition supporting quotes required")


# ---------------------------------------------------------------------------
# 2. Known-bad Nepali pairs still refuse
# ---------------------------------------------------------------------------

# The live pair from today's pick: Onlinekhabar and Setopati describing the same
# event in different words (78% word overlap, 5-word shared span).
LIVE_A = ("राष्ट्रिय प्रजातन्त्र पार्टी (राप्रपा) को आठौँ महाधिवेशन आजदेखि "
          "काठमाडौंको खुलामञ्चमा सुरु हुँदैछ ।")
LIVE_B = ("राष्ट्रिय प्रजात्रन्त्र पार्टी (राप्रपा) को महाधिवेशन आजदेखि सुरू हुँदैछ।")


def test_the_blindness_is_gone():
    assert se.tokens("राप्रपाको महाधिवेशन आजदेखि") == ["राप्रपाको", "महाधिवेशन", "आजदेखि"]


def test_nepali_that_both_sources_state_identically_is_accepted():
    quote = "राप्रपाको आठौँ महाधिवेशन आजदेखि काठमाडौंको खुलामञ्चमा सुरु हुँदैछ"
    q1 = quote + " भनेर जानकारी छ"
    q2 = "आज " + quote
    assert se.full_quote_support(quote, [q1, q2], min_quotes=2) == []


def test_todays_differently_worded_pair_still_refuses():
    claim = "महाधिवेशन आजदेखि खुलामञ्चमा सुरु हुँदैछ"
    errors = se.full_quote_support(claim, [LIVE_A, LIVE_B], min_quotes=2)
    assert errors, "a paraphrase pair must not pass the strict lane"
    assert any("source1" in e for e in errors) and any("source2" in e for e in errors)


def test_the_live_ledger_claim_also_refuses_on_a_publisher_typo():
    """One publisher spells प्रजातन्त्र, the other प्रजात्रन्त्र. Strict refuses; that is correct."""
    assert se.full_quote_support("राष्ट्रिय प्रजातन्त्र पार्टी (राप्रपा) को", [LIVE_A, LIVE_B], min_quotes=2)


def test_a_claim_in_neither_quote_refuses_on_both_lanes():
    claim = "महाधिवेशनमा ५ हजार प्रतिनिधि सहभागी हुनेछन्"
    assert se.full_quote_support(claim, [LIVE_A, LIVE_B], min_quotes=2)
    assert se.full_quote_support_paraphrase(claim, [LIVE_A, LIVE_B], min_quotes=2, allow_reorder=True)


# ---------------------------------------------------------------------------
# 3. Numbers, negation and verbatim still bite in Devanagari
# ---------------------------------------------------------------------------

def test_devanagari_number_mismatch_refuses():
    q = "बाढीले ५ जिल्लामा क्षति पुर्याएको छ"
    assert se.full_quote_support(q, [q, q], min_quotes=2) == []
    assert se.full_quote_support("बाढीले ७ जिल्लामा क्षति पुर्याएको छ", [q, q], min_quotes=2)


def test_devanagari_digits_fold_to_ascii():
    assert se.tokens("५ जिल्ला") == ["5", "जिल्ला"]
    assert "5" in se.tokens("५")


def test_devanagari_negation_mismatch_refuses():
    q = "सरकारले राहत वितरण गरेको छ"
    assert se.full_quote_support(q, [q, q], min_quotes=2) == []
    errors = se.full_quote_support("सरकारले राहत वितरण गरेको छैन", [q, q], min_quotes=2)
    assert any("negation mismatch" in e for e in errors), errors


def test_devanagari_verbatim_and_order_still_required():
    q = "आजदेखि महाधिवेशन सुरु हुँदैछ"
    assert se.full_quote_support(q, [q, q], min_quotes=2) == []
    # same words, different order
    assert se.full_quote_support("महाधिवेशन आजदेखि सुरु हुँदैछ", [q, q], min_quotes=2)
    # one extra word the sources never said
    assert se.full_quote_support(q + " भोलि", [q, q], min_quotes=2)
    # one source is not two
    assert se.full_quote_support(q, [q], min_quotes=2) == ["2 full-proposition supporting quotes required"]


def test_danda_is_punctuation_not_a_word():
    assert se.tokens("।।") == []
    assert se.full_quote_support("।", ["।", "।"], min_quotes=2) == ["Empty claim"]
