"""The drift gate runs on the news path, which writes research.json and no expanded-ledger.json.

Run 48943326862: "## Draft passed the validator" and then a bare FileNotFoundError, because content_drift read
expanded-ledger.json, which only the discovered-fact path writes. The gate is not skipped: it reads the same claims
from research.json.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))

import content_drift


def test_a_news_attempt_without_an_expanded_ledger_still_runs_the_check(tmp_path):
    (tmp_path / 'research.json').write_text(json.dumps({
        'topic': 'गत्लाङका घरमा जस्तापाता छाना',
        'claims': [{'id': 'c1', 'text': 'गत्लाङका घरमा जस्तापाता छाना भयो ।'}]}, ensure_ascii=False))
    (tmp_path / 'script_humanized.json').write_text(json.dumps({
        'lines': [{'n': 1, 'text': 'गत्लाङका घरमा जस्तापाता छाना भयो ।', 'claims': ['c1']}]}, ensure_ascii=False))
    problems = content_drift.run(str(tmp_path))
    assert isinstance(problems, list)


def test_the_drift_check_cannot_read_devanagari_yet(tmp_path):
    """Known hole, pinned so it is visible: content_drift tokenizes English, so a Nepali line that cites the wrong claim
    is NOT caught by this gate. The news path's real protection is validate()'s per-line quote support, which is
    Devanagari-aware. Recorded here rather than silently trusted."""
    (tmp_path / 'research.json').write_text(json.dumps({
        'topic': 'गत्लाङका घरमा जस्तापाता छाना',
        'claims': [{'id': 'c1', 'text': 'गत्लाङका घरमा जस्तापाता छाना भयो ।'}]}, ensure_ascii=False))
    (tmp_path / 'script_humanized.json').write_text(json.dumps({
        'lines': [{'n': 1, 'text': 'आकाशमा चन्द्रमा टल्किएको छ आज राति ।', 'claims': ['c1']}]}, ensure_ascii=False))
    assert content_drift.run(str(tmp_path)) == []
