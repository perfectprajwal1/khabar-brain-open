import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
from fact_pack_audit import audit_fact, admitted, PACK


def _fact(sources_per_claim=2, quotes=True):
    return {'id': 'demo', 'topic': 'demo', 'claims': [
        {'id': 'c1', 'text': 'x', 'sources': [
            {'publisher': 'A', 'url': 'https://a.example/1', 'quotes': ['q one'] if quotes else []},
            {'publisher': 'B', 'url': 'https://b.example/2', 'quote': 'q two' if quotes else ''},
        ][:sources_per_claim]},
    ]}


def test_good_fact_passes():
    assert audit_fact(_fact()) == []


def test_single_source_claim_fails():
    problems = audit_fact(_fact(sources_per_claim=1))
    assert any('2 or more' in p for p in problems)


def test_missing_quote_fails():
    problems = audit_fact(_fact(quotes=False))
    assert any('no supporting quote' in p for p in problems)


def test_admitted_partitions():
    ok, bad = admitted([_fact(), _fact(sources_per_claim=1)])
    assert [f['id'] for f in ok] == ['demo']
    assert len(bad) == 1 and bad[0][1], 'skipped fact must carry its reasons'


def test_current_pack_has_pickable_facts():
    pack = json.loads(PACK.read_text())
    facts = pack.get('facts', pack)
    ok, bad = admitted(facts)
    assert len(ok) >= 3, 'picker needs several pickable facts for variety: %r' % ([b[0] for b in bad],)
