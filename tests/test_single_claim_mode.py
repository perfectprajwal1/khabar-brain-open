import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
import pytest
import single_claim_mode as scm

WIKI = 'https://en.wikipedia.org/w/api.php?action=query&titles=X'
EXT = 'https://www.example-science.com/article'
Q_WIKI = 'A snailfish filmed at 8336 metres in the Izu-Ogasawara trench is the deepest fish ever caught on camera.'
Q_EXT = 'Researchers recorded a snailfish at 8336 metres, which is the deepest fish ever caught on camera, in the trench.'


def fact_one_claim():
    return {'topic': 'deepest fish ever filmed',
            'claims': [{'text': 'A snailfish at 8336 metres is the deepest fish ever caught on camera.',
                        'sources': [{'org': 'Wikipedia', 'url': WIKI, 'quotes': [Q_WIKI]},
                                    {'org': 'ScienceDaily', 'url': EXT, 'quotes': [Q_EXT]}]}],
            'do_not_state': []}


def pages_ok():
    filler = 'Background context paragraph. ' * 25
    return [{'url': WIKI, 'status': 'ok', 'text': filler + Q_WIKI + filler},
            {'url': EXT, 'status': 'ok', 'text': filler + Q_EXT + filler}]


def test_build_single_ledger_shape():
    led = scm.build_single_ledger(fact_one_claim())
    assert len(led['claims']) == 1
    assert led['claims'][0]['id'] == 'c1'
    assert {s['url'] for s in led['claims'][0]['sources']} == {WIKI, EXT}
    assert all(s['quote'] for s in led['claims'][0]['sources'])


def test_validate_single_ledger_accepts_one_claim():
    led = scm.build_single_ledger(fact_one_claim())
    assert scm.validate_single_ledger(led, pages_ok(), paraphrase=True) == []


def test_validate_single_ledger_rejects_multi_claim():
    led = scm.build_single_ledger(fact_one_claim())
    led['claims'].append(dict(led['claims'][0], id='c2'))
    assert scm.validate_single_ledger(led, pages_ok(), paraphrase=True) == [
        'single-claim mode needs exactly 1 claim, got 2']


def test_filter_passes_script_built_from_quotes():
    quotes = [Q_WIKI, Q_EXT]
    lines = [
        {'n': 1, 'text': 'What is the deepest fish ever caught on camera?', 'claims': []},
        {'n': 2, 'text': 'A snailfish was filmed at 8336 metres in the trench.', 'claims': ['c1']},
        {'n': 3, 'text': 'Researchers recorded a snailfish at 8336 metres in the trench.', 'claims': ['c1']},
    ]
    assert scm.filter_errors(lines, quotes) == []


def test_filter_flags_padded_writer_script():
    # GLM case 2: the writer pads the thin claim - every padded bit must be named.
    quotes = [Q_WIKI, Q_EXT]
    lines = [
        {'n': 1, 'text': 'This creature is the most resilient animal on Earth.', 'claims': []},
        {'n': 2, 'text': 'It survives at 12000 metres under crushing pressure.', 'claims': ['c1']},
        {'n': 3, 'text': 'Scientists at NASA filmed every snailfish species.', 'claims': ['c1']},
    ]
    errs = scm.filter_errors(lines, quotes)
    joined = ' | '.join(errs)
    assert "qualifier 'most'" in joined
    assert "number '12000'" in joined
    assert "entity 'NASA'" in joined
    assert "entity 'Earth'" in joined
    assert "qualifier 'every'" in joined
    assert any('line 1' in e for e in errs) and any('line 2' in e for e in errs) and any('line 3' in e for e in errs)


def test_filter_number_set_uses_validator_normalization():
    from claim_disagreement import signature
    _text, nums, _quals = scm.quote_vocabulary([Q_WIKI, Q_EXT])
    assert nums == signature(Q_WIKI + ' ' + Q_EXT)


def test_writer_repair_cap_then_skip():
    # GLM: hard cap of 2 repair attempts, then skip - never a third repair, never dead.
    from bounded_repair import generate, StageRejected
    quotes = [Q_WIKI, Q_EXT]
    padded = {'lines': [{'n': 1, 'text': 'The most extreme fish lives at 12000 metres.', 'claims': ['c1']}]}
    calls = {'n': 0}

    def fake_llm(prompt):
        calls['n'] += 1
        return padded, {}

    def check(value):
        return scm.filter_errors(value['lines'], quotes)

    with pytest.raises(StageRejected):
        generate('writer', 'prompt', fake_llm, check, max_repairs=2)
    assert calls['n'] == 3  # initial + exactly 2 repairs, no third


def test_filter_hook_question_exempt_from_content_rule_but_not_subsets():
    # GLM: hooks face the number/qualifier/entity subset rules; the content-word rule
    # mirrors drift and binds cited lines only - a genuine uncited question hook is exempt.
    quotes = [Q_WIKI, Q_EXT]
    lines = [{'n': 1, 'text': 'How far down can a fish possibly survive?', 'claims': []}]
    assert scm.filter_errors(lines, quotes) == []
    bad_num = [{'n': 1, 'text': 'Can a fish really live 9000 metres down?', 'claims': []}]
    errs = scm.filter_errors(bad_num, quotes)
    assert any("number '9000'" in e for e in errs)
    bad_qual = [{'n': 1, 'text': 'Is this the strangest animal ever?', 'claims': []}]
    assert scm.filter_errors(bad_qual, quotes) == []  # 'ever' is not a tracked qualifier
    bad_ent = [{'n': 1, 'text': 'Did NASA find this fish?', 'claims': []}]
    errs = scm.filter_errors(bad_ent, quotes)
    assert any("entity 'NASA'" in e for e in errs)


def test_filter_cited_lines_still_bound_by_content_rule():
    quotes = [Q_WIKI, Q_EXT]
    lines = [{'n': 2, 'text': 'It survives crushing pressure down there.', 'claims': ['c1']}]
    errs = scm.filter_errors(lines, quotes)
    assert any("word 'survive'" in e or "word 'crush'" in e for e in errs)
