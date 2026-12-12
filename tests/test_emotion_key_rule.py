"""The writer is told the exact emotion keys, because an invented one stops the run.

Run 48935975224, the first Nepali news reel to clear the word band and the opening: M02, "line 3: emotion 'concerned'
is not in assets/voice/styles.json (86 allowed keys); no silent remap". The prompt carried the styles dict as prose, so
the model answered with a prose word. The rule is unchanged and still hard; the prompt now states the keys.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

import emotion_rules


def test_every_allowed_key_is_named_in_the_rule():
    styles = json.loads((ROOT / 'assets/voice/styles.json').read_text())
    text = emotion_rules.key_rule_text(styles)
    for key in styles:
        if key.startswith('_'):
            continue
        assert key in text, key


def test_the_rule_says_an_invented_key_stops_the_run():
    text = emotion_rules.key_rule_text({'calm': 'slow', 'serious': 'flat'})
    assert 'exact strings' in text
    assert 'stops the run' in text


def test_an_invented_key_is_still_a_hard_finding():
    styles = {'calm': 'slow', 'serious': 'flat'}
    findings = emotion_rules.check([{'n': 1, 'text': 'कुकुरले टोकेपछि अस्पतालमा ।', 'emotion': 'concerned',
                                     'role': 'hook'}], styles)
    assert any(f['severity'] == emotion_rules.HARD and 'unknown-key' == f['rule'] for f in findings), findings
