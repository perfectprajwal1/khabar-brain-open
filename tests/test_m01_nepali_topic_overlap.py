"""M01's topic-overlap check reads Nepali, on a four-character stem (main, 2026-12-12).

The check compared content words with the English rules, so a Nepali topic and a Nepali claim had no words in common and
every Nepali fact dropped with "the verified claims share no content word with the discovery topic". Same blindness the
evidence gate had, one layer up: a repair, not a loosening.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "validator"))

import topic_from_claims as t


def test_an_inflected_topic_word_matches_its_claim_form():
    topic = "राप्रपाको आठौँ महाधिवेशन भोलिदेखि"
    claim = "राष्ट्रिय प्रजातन्त्र पार्टी (राप्रपा) को"
    assert t.overlap_words(topic, claim), "राप्रपाको and राप्रपा are the same word"


def test_a_claim_that_shares_nothing_still_refuses():
    topic = "राप्रपाको आठौँ महाधिवेशन भोलिदेखि"
    claim = "अध्यक्ष राजेन्द्र लिङ्देनले राजनीतिक प्रतिवेदन"
    assert t.overlap_words(topic, claim) == set()


def test_english_behaviour_is_untouched():
    assert t.overlap_words("the onion makes you cry", "cutting an onion releases an enzyme")
    assert t.overlap_words("the onion makes you cry", "the volcano erupted in iceland") == set()


def test_a_nepali_label_counts_its_own_words():
    assert t._content_count("महाधिवेशन भोलिदेखि") == 2
    assert t._content_count("भोलि") == 1          # a four-character word is a content word
    assert t._content_count("भो") == 0            # shorter than four characters is not
