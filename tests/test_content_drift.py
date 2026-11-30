import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
from content_drift import check_lines, check_topic, run

CLAIMS = [
    {'id': 'c1', 'text': 'The city of Chicago is named after a Native American word that described the characteristic odor of onions.',
     'sources': [{'url': 'u1', 'quote': 'The city of Chicago, once known for growing large amounts of onions, is named after a Native American word that described the characteristic odor of onions.'}]},
    {'id': 'c2', 'text': 'Onions are classified by color and taste.',
     'sources': [{'url': 'u2', 'quote': 'Onions are classified by their color (yellow, red, or white) and whether they are sweet or non-sweet.'}]},
]


def test_faithful_lines_pass():
    lines = [{'n': 1, 'text': 'Chicago is named after a Native American word about the odor of onions.', 'claims': ['c1']}]
    assert check_lines(lines, CLAIMS) == []


def test_nickname_drift_caught():
    # the real onion-video defect: "city nickname" never appears in the cited evidence
    lines = [{'n': 7, 'text': 'It turns out a city nickname and a kitchen staple share the same root.', 'claims': ['c1', 'c2']}]
    problems = check_lines(lines, CLAIMS)
    assert problems and problems[0][0] == 7 and 'nickname' in problems[0][1]


def test_major_hub_drift_caught():
    lines = [{'n': 2, 'text': 'The city was a major hub for growing huge amounts of onions.', 'claims': ['c1']}]
    problems = check_lines(lines, CLAIMS)
    assert problems and 'major' in problems[0][1] and 'huge' in problems[0][1]


def test_uncited_lines_exempt():
    lines = [{'n': 8, 'text': 'Which variety do you reach for when cooking?', 'claims': []}]
    assert check_lines(lines, CLAIMS) == []


def test_topic_must_be_addressed():
    lines = [{'n': 1, 'text': 'Chicago is named after a word about the odor of onions.', 'claims': ['c1']}]
    assert 'crying' in check_topic('Why onions make you crying', lines)
    assert check_topic('Chicago onions odor', lines) == []


def test_run_on_onion_artifact():
    # the real failed-good artifact shipped tonight: drift must be caught
    artifact = Path('/tmp/run-green')
    if not (artifact / 'script_humanized.json').exists():
        import pytest
        pytest.skip('artifact not present')
    problems = run(artifact)
    assert any('nickname' in p or 'major' in p for p in problems)
