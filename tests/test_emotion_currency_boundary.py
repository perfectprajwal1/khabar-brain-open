"""A currency marker is a word, not a substring (run 48946781894 stopped the voice pass on it)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'validator'))

import emotion_rules as er

STYLES = json.loads((ROOT / 'assets/voice/styles.json').read_text(encoding='utf-8'))


def test_a_word_that_ends_in_ru_is_not_a_price_line():
    assert er.number_hits('अहिले पालिकाले केही पहलहरू गरिरहेको छ') == []
    assert er.number_hits('मौलिकता हराउँदा स्थानीयहरू भन्छन्') == []


def test_a_real_price_line_still_hits():
    assert 'रू' in er.number_hits('यसको मूल्य रू ५०० छ')
    assert 'रू' in er.number_hits('रू५०० मा बिक्री भयो')


def test_repair_does_not_fight_the_fact_safe_rule():
    """A price line boxed in by neutrals: the three-in-a-row rule must not push it off a fact-safe key."""
    lines = [
        {'n': 1, 'text': 'गाउँको पहिचान किन हराउँदै छ?', 'emotion': 'curious', 'role': 'hook'},
        {'n': 2, 'text': 'पहिले ढुङ्गाको गारो र काठको छाना थियो।', 'emotion': 'neutral', 'role': 'body'},
        {'n': 3, 'text': 'भूकम्पपछि बनाउने तरिका फेरियो।', 'emotion': 'neutral', 'role': 'body'},
        {'n': 4, 'text': 'जस्तापाताले घर चिसो बनायो।', 'emotion': 'neutral', 'role': 'body'},
        {'n': 5, 'text': 'यसको मूल्य रू ५०० प्रति घर थियो।', 'emotion': 'neutral', 'role': 'body'},
        {'n': 6, 'text': 'अर्को के बुझाउने? तल कमेन्ट गर्नुहोस्।', 'emotion': 'warm', 'role': 'takeaway'},
    ]
    fixed, _report = er.enforce(lines, STYLES)
    assert fixed[4]['emotion'] in er.FACT_SAFE
