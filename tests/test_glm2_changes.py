"""pk 2026-12-04 'fix' (GLM repo analysis): refill keeps accepted facts, re-hook band, reviewer flags
warning-first, hook fan-out filters, brand rules file, role name."""
import sys, json
from pathlib import Path
R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / 'scripts')); sys.path.insert(0, str(R / 'validator'))
import viral_rules, validate_draft, hook_fanout, llm, gemini


def L(n, rehook_at=None):
    ls = [{'n': i + 1, 'text': 'x', 'claims': ['c1'], 'role': 'body'} for i in range(n)]
    if rehook_at: ls[rehook_at - 1]['role'] = 'rehook'
    return ls


def test_rehook_band():
    assert viral_rules.rehook_position_errors(L(10, 4)) == []        # composer output at 10 lines
    assert viral_rules.rehook_position_errors(L(8, 4)) == []
    assert viral_rules.rehook_position_errors(L(8, 1))               # too early
    assert viral_rules.rehook_position_errors(L(8, 8))               # too late
    assert viral_rules.rehook_position_errors(L(8)) == []            # none = fine
    assert viral_rules.rehook_position_errors(L(3, 1)) == []


def test_review_flags_warning_first(monkeypatch):
    monkeypatch.delenv('KB_REVIEW_GATE_HARD', raising=False)
    assert validate_draft.review_gate_errors({'answer_leak': True, 'loop_closed': False}, True) == []
    monkeypatch.setenv('KB_REVIEW_GATE_HARD', '1')
    assert len(validate_draft.review_gate_errors({'answer_leak': True, 'loop_closed': False}, True)) == 2
    assert validate_draft.review_gate_errors({}, True) == []          # missing never blocks
    assert validate_draft.review_gate_errors({'loop_closed': False}, False) == []


def test_role_and_review_prompt():
    assert llm.provider_for('hook_ideas') == llm.WRITER
    import compact_story_prompts as c
    s = c.review([{'n': 1, 'text': 'a', 'claims': []}], {'topic': 't', 'claims': [], 'do_not_state': []})
    assert 'answer_leak' in s and 'loop_closed' in s


CL = {'claims': [{'id': 'c1', 'text': 'Mount Everest is 8849 meters tall.',
                  'sources': [{'quote': 'Mount Everest is 8849 meters tall, the highest mountain.'}]},
                 {'id': 'c2', 'text': 'It sits on the Nepal China border.',
                  'sources': [{'quote': 'It sits on the Nepal China border.'}]}]}


def fake(hooks):
    return lambda p: ({'hooks': hooks}, {'provider': 'fake'})   # llm.run returns (obj, meta)


def test_fanout_filters(tmp_path):
    hooks = [
        {'text': 'Nobody talks about this part of Everest', 'drop': False},   # Hook-book clone
        {'text': 'Everest is 9000 meters tall', 'drop': False},               # invented digit
        {'text': 'Everest is always growing', 'drop': False},                 # unsupported absolute
        {'text': 'Only Everest is this tall', 'drop': False},                 # scope word not in claims
        {'text': 'Gives it away', 'drop': True},                              # model drop flag
        {'text': 'How tall is Mount Everest?', 'drop': False},
        {'text': 'Everest is 8849 meters tall', 'drop': False},               # GLM 2026-12-05: digit hooks are ALWAYS dropped (spoken_contract bans digits in the opening; a digit hook can never survive the writer)
        {'text': 'Who climbed Everest first?', 'drop': False},               # words not in the claims (drift)
    ]
    out = hook_fanout.fanout(CL, fake(hooks), out_path=tmp_path / 'h.json')
    assert [h['text'] for h in out] == ['How tall is Mount Everest?']
    assert out[0]['claim'] == 'c1'   # GLM 2026-12-05: kept hooks carry the claim the writer must cite on line 1
    assert json.loads((tmp_path / 'h.json').read_text())['raw_count'] == 8


def test_fanout_failsafe():
    def boom(p): raise RuntimeError('x')
    assert hook_fanout.fanout(CL, boom) == []
    assert hook_fanout.fanout(CL, lambda p: ({'nope': 1}, {})) == []
    assert hook_fanout.fanout({'claims': []}, fake([])) == []
    assert hook_fanout.fanout(CL, lambda p: ('bad', {})) == []


def test_brand_rules_file():
    d = json.loads((R / 'assets' / 'brand_rules.json').read_text())
    assert len(d['rules']) == 10 and all(isinstance(x, str) for x in d['rules'])
    assert 'automatically' in d['rules'][0]


def test_refill_keeps_accepted_facts_after_provider_stop(tmp_path, monkeypatch):
    import build_reserve
    monkeypatch.setattr(build_reserve, 'RESERVE', tmp_path / 'reserve.json')
    monkeypatch.setattr(build_reserve, 'PACK', tmp_path / 'pack.json')
    monkeypatch.setattr(build_reserve, 'HIST', tmp_path / 'hist.json')
    calls = []
    def disc(outdir, maxn, apply):
        calls.append(1)
        if len(calls) == 1:
            return [{'id': 'alpha-fact', 'topic': 'alpha mountain river', 'claim': 'alpha mountain river flows'}]
        raise gemini.Stop('Groq HTTP 400 max completion tokens')
    added = build_reserve.refill(tmp_path, target=30, rounds=5, discover=disc, write_check=lambda f: [])
    assert added == ['alpha-fact'] and len(calls) == 2
    assert json.loads((tmp_path / 'reserve.json').read_text())['facts'][0]['id'] == 'alpha-fact'


def test_fanout_writer_word_rules():
    # GLM 2026-12-05: the filter uses content_drift's own word rules, so it predicts the
    # writer's drift check exactly - including its asymmetric stemmer ('changes' -> 'chang'
    # still misses the quote's 'change'; run 47374278688 burned a topic's call budget on that).
    cl = {'claims': [{'id': 'c1', 'text': 'The inner core can change its rotation over years.',
                      'sources': [{'quote': 'The inner core can change its rotation over years.'}]}]}
    out = hook_fanout.fanout(cl, fake([{'text': 'Inner core rotation changes', 'drop': False},
                                        {'text': 'The inner core can change', 'drop': False}]))
    assert [h['text'] for h in out] == ['The inner core can change']
    assert out[0]['claim'] == 'c1'
