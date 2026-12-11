"""The accent sticker rule: one accent, and only where it earns its place.

pk 2026-12-11 via main (GLM visual review): an accent on every card is wallpaper. The hook and the strange-part
card may carry one; a body card carries none; a hook that already has its own art sticker carries none either,
so no card ever shows two decorations.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

import accent_stickers
import frozen_lines_ne as fz

REHOOK_NE = fz.FROZEN[fz.REHOOK_EN]


def timeline(hook_art=False):
    return {
        'topic': 'Water under the deep sea',
        'icons': {},
        'scenes': [
            {'id': 's0', 'at_s': 0, 'kind': 'icon', 'eyebrow': 'THE FACT', 'title': 'समुद्रको पानी',
             'narration': 'समुद्रको पानी किन नुनिलो हुन्छ?', 'typography': {'lines': ['किन'], 'effect': 'pop'},
             **({'art': {'icon': 'bolt'}} if hook_art else {})},
            {'id': 's1', 'at_s': 4, 'kind': 'icon', 'title': 'नुन', 'narration': 'समुद्री पानीमा नुन हुन्छ।'},
            {'id': 's2', 'at_s': 8, 'kind': 'icon', 'title': REHOOK_NE, 'narration': REHOOK_NE},
            {'id': 's3', 'at_s': 12, 'kind': 'icon', 'title': 'अन्त्य', 'narration': 'अन्त्य।'},
        ],
    }


def test_no_scene_carries_more_than_one_accent():
    out = accent_stickers.apply(timeline())
    for scene in out['scenes']:
        assert len(scene.get('accent_icons') or []) <= 1, scene


def test_only_the_hook_and_the_strange_part_may_carry_one():
    out = accent_stickers.apply(timeline())
    by_id = {s['id']: s for s in out['scenes']}
    assert by_id['s1']['accent_icons'] == []
    assert by_id['s3']['accent_icons'] == []
    assert len(by_id['s0']['accent_icons']) == 1          # the hook matches on the topic ("water")
    # The strange part is allowed an accent, but a frozen line carries no concept keyword, so in practice it
    # gets none. Allowed is not the same as filled, and the report says which one happened.
    report = {r['scene']: r for r in out['accent_icon_selection']}
    assert 'no accent' not in report['s2']['scope']
    assert by_id['s2']['accent_icons'] == []


def test_a_hook_with_its_own_art_sticker_gets_no_accent():
    out = accent_stickers.apply(timeline(hook_art=True))
    by_id = {s['id']: s for s in out['scenes']}
    assert by_id['s0']['accent_icons'] == []


def test_the_report_says_why_a_scene_got_nothing():
    out = accent_stickers.apply(timeline())
    report = {r['scene']: r for r in out['accent_icon_selection']}
    assert 'no accent' in report['s1']['scope']
    assert report['s1']['icons'] == []
