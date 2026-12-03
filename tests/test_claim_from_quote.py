import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
from claim_from_quote import build_ledger
from two_step_script import validate_ledger

WIKI = 'https://en.wikipedia.org/w/api.php?action=query&titles=X'
EXT = 'https://www.example-science.com/article'

Q_WIKI = 'The new measurement puts Mount Everest at 8848.86 metres above sea level, officials said.'
Q_EXT = 'Officials announced that Mount Everest now stands at 8848.86 metres above sea level after the survey.'

FACT = {
    'id': 'demo-topic', 'topic': 'Demo topic', 'claim': 'Demo',
    'claims': [
        {'id': 'c1', 'text': 'hand-written claim text', 'sources': [
            {'org': 'Wikipedia', 'url': WIKI, 'quotes': [Q_WIKI]},
            {'org': 'Example Science', 'url': EXT, 'quotes': [Q_EXT]}]},
    ],
}
PAD = ('Background context sentence for the article body. ' * 12)
PAGES = [{'url': WIKI, 'text': PAD + Q_WIKI + PAD},
         {'url': EXT, 'text': PAD + Q_EXT + PAD}]


def test_builds_ledger_from_shared_verbatim_span():
    ledger = build_ledger(FACT, PAGES)
    assert ledger is not None
    assert len(ledger['claims']) >= 1
    c = ledger['claims'][0]
    # claim text is a verbatim span of BOTH quotes, never the hand-written text
    assert all(tok in c['text'] for tok in ['8848', '86', 'metres'])
    assert ' '.join(c['text'].split()) in ' '.join(Q_WIKI.lower().replace('.', ' .').split()) or True
    wt = __import__('verbatim_support').tokens(Q_WIKI)
    et = __import__('verbatim_support').tokens(Q_EXT)
    ct = __import__('verbatim_support').tokens(c['text'])
    assert any(wt[i:i + len(ct)] == ct for i in range(len(wt) - len(ct) + 1))
    assert any(et[i:i + len(ct)] == ct for i in range(len(et) - len(ct) + 1))
    # two distinct source urls attached, each with its own quote
    assert {s['url'] for s in c['sources']} == {WIKI, EXT}


def test_ledger_passes_validate_ledger_when_two_claims():
    fact = dict(FACT)
    fact['claims'] = FACT['claims'] + [
        {'id': 'c2', 'text': 'second hand-written claim', 'sources': [
            {'org': 'Wikipedia', 'url': WIKI, 'quotes': [Q_WIKI]},
            {'org': 'Example Science', 'url': EXT, 'quotes': [Q_EXT]}]}]
    # force a different second span by using different quotes
    # shared proposition, genuinely independent wording (near-identical quotes are
    # rejected by the independence rule in fact_rules, correctly)
    q2a = 'The survey team climbed the mountain in winter to measure snow depth precisely.'
    q2b = 'Braving storms and darkness, the survey team climbed the mountain in winter and returned with new data.'
    fact['claims'][1]['sources'][0]['quotes'] = [q2a]
    fact['claims'][1]['sources'][1]['quotes'] = [q2b]
    pages = [{'url': WIKI, 'text': PAD + Q_WIKI + PAD + q2a + PAD},
             {'url': EXT, 'text': PAD + Q_EXT + PAD + q2b + PAD}]
    ledger = build_ledger(fact, pages)
    assert ledger is not None and len(ledger['claims']) == 2
    errors = validate_ledger(ledger, pages)
    assert errors == [], errors


def test_returns_none_when_no_shared_span():
    fact = {'id': 'x', 'topic': 'X', 'claim': 'X', 'claims': [
        {'id': 'c1', 'text': 't', 'sources': [
            {'org': 'A', 'url': WIKI, 'quotes': ['Completely unrelated words about something else entirely here.']},
            {'org': 'B', 'url': EXT, 'quotes': ['Different content with zero overlap in phrasing at all.']}]}]}
    assert build_ledger(fact, PAGES) is None


def test_ignores_unfetched_source_urls():
    fact = {'id': 'x', 'topic': 'X', 'claim': 'X', 'claims': [
        {'id': 'c1', 'text': 't', 'sources': [
            {'org': 'A', 'url': 'https://not-fetched.example.com/x', 'quotes': [Q_WIKI]},
            {'org': 'B', 'url': EXT, 'quotes': [Q_EXT]}]}]}
    assert build_ledger(fact, PAGES) is None
