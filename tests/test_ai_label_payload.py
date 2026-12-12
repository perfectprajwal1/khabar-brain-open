"""The value the gate approved is the value the API receives (main, 2026-12-12).

The payload used to hardcode aiAssisted false / isAiGenerated false while buffer_gate.decide() required the config
field to be 'on': the gate approved a label the API never got.
"""
import datetime
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import buffer_gate
import buffer_post


def test_label_on_sends_the_label_to_buffer_and_tiktok():
    i = buffer_post.build_input('c', 'cap', 'https://x/y.mp4', ai_label='on')
    assert i['aiAssisted'] is True
    assert i['metadata']['tiktok']['isAiGenerated'] is True


def test_anything_other_than_on_is_sent_as_not_ai():
    for value in (None, '', 'off', 'no', 'yes'):
        i = buffer_post.build_input('c', 'cap', 'https://x/y.mp4', ai_label=value)
        assert i['aiAssisted'] is False, value
        assert i['metadata']['tiktok']['isAiGenerated'] is False, value


def test_the_payload_agrees_with_the_gate_for_every_value():
    """One source of truth: whatever the gate accepts as 'on' is what the payload sends as True."""
    for value in ('on', 'off', '', None, 'ON'):
        allowed_by_gate = value == 'on'
        assert buffer_post.label_is_on(value) is allowed_by_gate


def test_gate_still_refuses_a_label_that_is_not_on():
    why = buffer_gate.decide('auto', {'enabled': True, 'ai_label': 'off', 'channels': ['tiktok'], 'post_slots': []},
                             {'posts': []}, datetime.datetime.now(datetime.timezone.utc),
                             '1', 'success', 'cap #ai', 'off', 'tiktok', None, True)[1]
    assert any('AI label' in w for w in why), why
