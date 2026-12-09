"""pk 2026-12-09 'Loosen it' lane: deterministic pack-fact ledgers carry the fact's
own claims; one source entry per (org,url), keeping the quote that covers the most
claim tokens so owner-diversity checks see independent sources only."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import single_claim_mode


def test_build_pack_ledger_one_entry_per_org_best_quote():
    fact = {'topic': 'T', 'do_not_state': ['x'], 'claims': [
        {'text': 'wombat intestines shape cubes', 'sources': [
            {'org': 'A', 'url': 'u1', 'quotes': ['unrelated filler words here', 'intestines shape the cubes']},
            {'org': 'B', 'url': 'u2', 'quote': 'cubes form inside intestines'}]},
        {'text': 'claim two', 'sources': [{'org': 'C', 'url': 'u3', 'quotes': ['q4']}]},
    ]}
    led = single_claim_mode.build_pack_ledger(fact)
    assert led['topic'] == 'T' and led['do_not_state'] == ['x']
    assert [c['id'] for c in led['claims']] == ['c1', 'c2']
    s1 = led['claims'][0]['sources']
    assert len(s1) == 2  # one per org, not one per quote
    assert s1[0] == {'publisher': 'A', 'url': 'u1', 'quote': 'intestines shape the cubes'}
    assert s1[1] == {'publisher': 'B', 'url': 'u2', 'quote': 'cubes form inside intestines'}
