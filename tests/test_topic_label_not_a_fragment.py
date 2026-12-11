"""Run 48691787662: the derived topic was half a sentence from a claim, and the topic gate died on it."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import content_drift  # noqa: E402
import topic_from_claims  # noqa: E402


CLAIMS = [
    {'id': 'c1', 'text': 'The Brine Pool and other brine lakes in the Gulf of Mexico are caused by dissolution of buried salt deposits.'},
    {'id': 'c2', 'text': 'It exists inside of the ocean because its very salty water is denser than the surrounding water.'},
    {'id': 'c4', 'text': 'A brine pool, sometimes called an underwater lake, is a volume of brine collected in a seafloor depression.'},
]


def test_pronoun_fragment_is_never_the_label():
    label = topic_from_claims.derive_topic('Underwater lakes exist on the ocean floor', CLAIMS)
    # the old clip produced "It exists inside of the ocean because its very salty water", and the topic
    # gate then demanded the script say "because"
    assert label == 'A brine pool'
    assert 'because' not in label and not label.lower().startswith('it ')


def test_the_discovery_string_is_not_substituted():
    # run 48694292079: the fallback label "Underwater lakes exist on the ocean floor" failed the composer
    # because "underwater" and "floor" are in no cited quote. The label has to be claim words.
    label = topic_from_claims.derive_topic('Underwater lakes exist on the ocean floor', CLAIMS)
    assert label != 'Underwater lakes exist on the ocean floor'
    assert topic_from_claims.derive_topic('Underwater lakes exist', [{'id': 'c1', 'text': 'It exists underwater.'}]) is None


def test_label_cuts_at_its_connector_and_keeps_its_subject():
    label = topic_from_claims.derive_topic(
        'Brine pools have their own shorelines', [{'id': 'c1', 'text': 'Brine pools have their own shorelines and waves because the brine is dense.'}])
    assert label == 'Brine pools have their own shorelines and waves'
    assert 'because' not in label


def test_topic_gate_passes_on_a_script_that_addresses_the_label():
    label = topic_from_claims.derive_topic('Underwater lakes exist on the ocean floor', CLAIMS)
    lines = [{'n': 1, 'text': 'A brine pool sits on the sea floor with its own shoreline.'}]
    assert content_drift.check_topic(label, lines) == []
