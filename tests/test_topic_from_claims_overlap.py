"""pk 2026-12-09: the topic-overlap guard counts inflections as the same word.
An excerpted quote ('block-like poops') must still satisfy a topic promising
'poop' - the drift guard's teeth stay for genuinely unrelated claims."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import topic_from_claims


def test_inflected_quote_satisfies_topic_overlap():
    claims = [{'id': 'c1', 'text': 'has block-like poops because of the shape of its intestines'}]
    assert topic_from_claims.derive_topic('Wombats poop cubes', claims) is not None


def test_unrelated_claims_still_drop():
    claims = [{'id': 'c1', 'text': 'a rover recorded whirlwinds across the northern plains'}]
    assert topic_from_claims.derive_topic('Wombats poop cubes', claims) is None
