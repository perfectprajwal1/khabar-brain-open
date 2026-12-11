"""The propose prompts ask for a copied sentence and a stated pairing (main 2026-12-11).

The builders can only bank what a page says, so a candidate written as a summary of what the pages are about
dies at admission no matter how true it is. These tests hold the two prompt requirements that change that, and
hold the rules the prompts already carried so a later edit cannot trade them away.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import discover_facts  # noqa: E402

PROMPTS = [discover_facts.PROPOSE_PROMPT, discover_facts.OFFICIAL_PROPOSE_PROMPT]


def test_both_prompts_ask_for_a_sentence_seen_word_for_word():
    for p in PROMPTS:
        assert 'SENTENCE FIRST' in p
        assert 'word for word' in p
        assert 'do not summarise' in p.lower()


def test_both_prompts_ask_for_the_pairing_explicitly():
    general, official = PROMPTS
    assert 'PAIRING EXPLICIT' in general
    assert 'INSTITUTIONAL OR REFERENCE' in general
    assert 'Never pair a reference page with a news item' in general
    assert 'PAIRING' in official
    assert 'en.wikipedia.org article on the same subject is the preferred pair' in official


def test_the_claim_text_is_asked_for_as_the_copied_sentence():
    for p in PROMPTS:
        assert 'copied word for word from both cited pages' in p


def test_the_rules_that_were_already_there_survive():
    for p in PROMPTS:
        assert 'No politics, news, celebrities, sports, deaths, war, religion or health advice' in p
        assert 'Do NOT write quotes' in p
        assert 'do_not_state' in p
    assert 'no numbers unless every source states the same number' in PROMPTS[0]
