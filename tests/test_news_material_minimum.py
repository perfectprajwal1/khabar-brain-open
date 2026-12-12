"""The news body needs four propositions; the reserve keeps its line-floor rule (main, 2026-12-12)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "validator"))

import topic_supply as ts


def _ledger(n):
    return {'ledger': {'claims': [{'id': 'c%d' % i, 'text': 'proposition number %d about the thing' % i}
                                  for i in range(n)]}}


def test_the_news_path_needs_four_propositions():
    assert ts.body_lines('ne', 'news') == 4
    assert ts.can_support(_ledger(4), lang='ne', path='news')[0] is True
    assert ts.can_support(_ledger(3), lang='ne', path='news')[0] is False


def test_the_reserve_path_is_unchanged():
    assert ts.body_lines('en', 'reserve') == 6
    assert ts.can_support(_ledger(4), lang='en', path='reserve')[0] is False
    assert ts.can_support(_ledger(6), lang='en', path='reserve')[0] is True


def test_two_propositions_are_still_refused_on_both_paths():
    for path in ('news', 'reserve'):
        ok, why = ts.can_support(_ledger(2), lang='ne', path=path)
        assert not ok and 'S1 thin material' in why


def test_duplicate_propositions_count_once():
    led = {'ledger': {'claims': [{'id': 'c1', 'text': 'the same sentence about one thing'},
                                 {'id': 'c2', 'text': 'the same sentence about one thing'}]}}
    assert ts.distinct_propositions(led) == 1
