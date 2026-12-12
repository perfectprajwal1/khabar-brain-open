"""Span-first banking: a reserve fact carries the claims its own sources actually state (main 2026-12-11).

pk's rule is that the material changes, not the gate. 12 of 26 banked reserve facts and 7 of 33 pack facts
already have a valid two-source ledger available, and the write stage fails them anyway because it checks the
fact's own model-written claims. Span-first rewrites the fact to that ledger at admission, and declines to bank
a fact whose sources cannot support one. Off by default, so nothing changes until a caller asks for it.
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import build_reserve  # noqa: E402

LEDGER = {'claims': [
    {'text': 'Venus is the hottest planet in our solar system',
     'sources': [{'publisher': 'NASA', 'url': 'https://www.nasa.gov/venus',
                  'quote': 'Venus is the hottest planet in our solar system, with surface temperatures about 872 F'},
                 {'publisher': 'Natural History Museum', 'url': 'https://en.wikipedia.org/wiki/Venus',
                  'quote': 'Venus is the hottest planet in our solar system by a wide margin'}]},
    {'text': 'one day on Venus takes 243 Earth days',
     'sources': [{'publisher': 'European Space Agency', 'url': 'https://www.esa.int/venus',
                  'quote': 'It rotates very slowly, so one day on Venus takes 243 Earth days'},
                 {'publisher': 'Wikipedia', 'url': 'https://en.wikipedia.org/wiki/Venus',
                  'quote': 'A sidereal day on Venus takes 243 Earth days, longer than its year'}]},
    {'text': 'Venus has a thick atmosphere of carbon dioxide',
     'sources': [{'publisher': 'Wikipedia', 'url': 'https://en.wikipedia.org/wiki/Venus',
                  'quote': 'Venus has a thick atmosphere of carbon dioxide and clouds of sulfuric acid'},
                 {'publisher': 'NASA', 'url': 'https://www.nasa.gov/venus',
                  'quote': 'Venus has a thick atmosphere of carbon dioxide that traps heat'}]},
]}


def FACT(i='venus', topic='Venus spins backwards slowly', claim='Venus is a slow, hot world with a backwards spin.'):
    return {'id': i, 'topic': topic, 'claim': claim,
            'claims': [{'text': 'Venus is a slow, hot world with a backwards spin.',
                        'sources': [{'url': 'https://www.esa.int/venus', 'quote': 'model-written sentence'}]}]}


def test_the_fact_is_banked_with_the_claims_its_sources_state(monkeypatch):
    monkeypatch.setattr(build_reserve, 'span_ledger', lambda f, fetch_pages=None: (LEDGER, 'quote-first: 2 claims'))
    out, note = build_reserve.span_first_fact(FACT())
    assert out['span_built'] is True
    assert [c['text'] for c in out['claims']] == [c['text'] for c in LEDGER['claims']]
    assert out['claim'] == LEDGER['claims'][0]['text']
    assert out['topic_proposed'] == 'Venus spins backwards slowly'


def test_a_fact_with_no_ledger_is_declined_rather_than_banked(monkeypatch):
    monkeypatch.setattr(build_reserve, 'span_ledger',
                        lambda f, fetch_pages=None: (None, 'no ledger its sources support'))
    out, note = build_reserve.span_first_fact(FACT())
    assert out is None
    assert 'no ledger' in note


def test_the_told_topic_is_derived_from_the_verified_claims(monkeypatch):
    monkeypatch.setattr(build_reserve, 'span_ledger', lambda f, fetch_pages=None: (LEDGER, 'ok'))
    out, _ = build_reserve.span_first_fact(FACT(topic='Venus spins backwards slowly'))
    assert out['topic'] != 'Venus spins backwards slowly'
    assert 'venus' in out['topic'].lower()


def test_a_span_that_does_not_relate_to_the_discovery_topic_is_declined(monkeypatch):
    # the reel would promise one thing and prove another, which the write stage refuses anyway
    monkeypatch.setattr(build_reserve, 'span_ledger', lambda f, fetch_pages=None: (LEDGER, 'ok'))
    out, note = build_reserve.span_first_fact(FACT(topic='Moon dust smells like gunpowder'))
    assert out is None
    assert 'content word' in note


def test_a_built_claim_that_still_fails_the_gate_is_dropped(monkeypatch):
    # quote_first.validate_ledger passed cornea with a claim that failed a negation mismatch: a built ledger is
    # not by itself proof that the claims ship, so each one is re-checked and the failures are dropped
    import claim_repair
    monkeypatch.setattr(build_reserve, 'span_ledger', lambda f, fetch_pages=None: (LEDGER, 'ok'))
    monkeypatch.setattr(claim_repair, 'ledger_errors',
                        lambda c, t='': ['source2: negation mismatch'] if 'hottest' in c['text'] else [])
    out, note = build_reserve.span_first_fact(FACT())
    assert out is not None
    assert [c['text'] for c in out['claims']] == [LEDGER['claims'][1]['text'], LEDGER['claims'][2]['text']]


def test_too_few_gate_passing_claims_declines_the_fact(monkeypatch):
    import claim_repair
    monkeypatch.setattr(build_reserve, 'span_ledger', lambda f, fetch_pages=None: (LEDGER, 'ok'))
    monkeypatch.setattr(claim_repair, 'ledger_errors', lambda c, t='': ['numbers not in quote'])
    out, note = build_reserve.span_first_fact(FACT())
    assert out is None
    assert 'only 0 of 3' in note


def test_span_ledger_declines_a_fact_with_one_fetchable_source():
    fact = FACT()
    led, why = build_reserve.span_ledger(fact, fetch_pages=lambda f: {
        'https://a.example/venus': {'status': 'ok', 'text': 'Venus is the hottest planet in our solar system.'}})
    assert led is None
    assert 'fewer than 2' in why


def test_span_ledger_declines_sources_that_share_nothing():
    fact = FACT()
    led, why = build_reserve.span_ledger(fact, fetch_pages=lambda f: {
        'https://a.example/venus': {'status': 'ok', 'text': 'Venus has a thick atmosphere of carbon dioxide and clouds of sulphuric acid.'},
        'https://b.example/venus': {'status': 'ok', 'text': 'The planet is named after the Roman goddess of love and beauty.'}})
    assert led is None


class TestRefill:
    def setup_method(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.saved = (build_reserve.RESERVE, build_reserve.PACK, build_reserve.HIST)
        build_reserve.RESERVE = root / 'reserve.json'
        build_reserve.PACK = root / 'pack.json'
        build_reserve.HIST = root / 'hist.json'
        build_reserve.PACK.write_text(json.dumps({'facts': []}))
        build_reserve.HIST.write_text(json.dumps({}))
        self.root = root

    def teardown_method(self):
        build_reserve.RESERVE, build_reserve.PACK, build_reserve.HIST = self.saved
        self.tmp.cleanup()

    def _refill(self, **kw):
        cands = [[FACT('kept-one', 'Venus spins backwards slowly'),
                  FACT('declined-one', 'Moon dust smells like gunpowder', 'Lunar dust smells like gunpowder.')]]
        return build_reserve.refill(self.root, target=5, rounds=1, discover=lambda *a, **k: cands.pop(0),
                                    write_check=lambda f: [], **kw)

    def test_off_by_default_so_nothing_changes_unless_asked(self):
        assert self._refill() == ['kept-one', 'declined-one']

    def test_on_it_banks_only_what_its_sources_support(self, monkeypatch):
        monkeypatch.setattr(build_reserve, 'span_ledger',
                            lambda f, fetch_pages=None: (LEDGER, 'ok') if f['id'] == 'kept-one'
                            else (None, 'no ledger its sources support'))
        added = self._refill(span_first=True)
        assert added == ['kept-one']
        res = json.loads(build_reserve.RESERVE.read_text())
        assert [f['id'] for f in res['facts']] == ['kept-one']
        assert res['facts'][0]['span_built'] is True
        assert [c['text'] for c in res['facts'][0]['claims']] == [c['text'] for c in LEDGER['claims']]
        checks = json.loads((self.root / 'reserve-span-checks.json').read_text())
        assert [c['ok'] for c in checks] == [True, False]
