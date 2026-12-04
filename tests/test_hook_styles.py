"""Hook-style skill (pk 2026-12-04 'make a skill and add this'): original hooks pass,
Hook-book anchor clones are rejected; all 5 styles load."""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import hook_styles


def test_anchor_clone_detected():
    # filled-in anchor = clone, must be caught
    assert hook_styles.clone_of_template('Nobody talks about this part of GPS satellites')
    assert hook_styles.clone_of_template('Why does nobody talk about time zones?')


def test_original_hook_passes():
    assert hook_styles.clone_of_template('Did your phone just slow down?') is None
    assert hook_styles.clone_of_template('The Moon is drifting away from us') is None
    assert hook_styles.clone_of_template('Your map is lying to you') is None


def test_short_and_empty_safe():
    assert hook_styles.clone_of_template('') is None
    assert hook_styles.clone_of_template('Wow') is None


def test_all_five_styles_present():
    d = json.loads((Path(__file__).resolve().parent.parent / 'assets' / 'hooks' / 'hook_styles.json').read_text())
    ids = {s['id'] for s in d['styles']}
    assert ids == {'curiosity', 'bold', 'story', 'value', 'question'}
    assert sum(len(s['anchors']) for s in d['styles']) == 50


def test_skill_file_has_originality_rule():
    t = (Path(__file__).resolve().parent.parent / 'skills' / 'hook-styles' / 'SKILL.md').read_text()
    assert 'ORIGINAL' in t and 'never copy' in t.lower()
    for s in ('Curiosity', 'Bold', 'Story', 'Value', 'Question'):
        assert s in t
