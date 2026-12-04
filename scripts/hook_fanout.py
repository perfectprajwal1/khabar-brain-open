"""Hook fan-out (GLM plan part 4, pk 2026-12-04 'fix'): candidate hooks BEFORE the writer runs.

Input is the VERIFIED research ledger only; the model picks wording and mechanism, facts stay the
ledger's. Code re-checks every candidate: the model's own drop flag, the writer's own drift rule (4+ letter words must appear in the claims or quotes), viral_rules.hook_errors, the
Hook-book clone check, a hard digit rule (every number in a hook exists in the claims) and the
unsupported-absolute check. Returns ranked hooks, or [] which means: writer runs as before.
Never loosens a check: the chosen hook is still a script line under every writer check.

GLM 2026-12-05 (pk: "Ask glm how to fix it for any new reel in future"): candidates are now
re-checked against the rules the writer ACTUALLY faces, per cited claim:
- spoken_contract bans digits in the opening, so digit hooks are dropped here (a digit hook
  could never survive the writer).
- the drift check judges the CITED claim's pool, not a global blob of all claims: a word from
  claim B's quote no longer gets a hook forced onto claim A. The match uses content_drift's
  own word rules, so this filter predicts the writer's drift check exactly.
- the writer's quote-support check (quote_first.line_supported: numbers, names, negation,
  hedges, absolutes) must pass for the cited claim, and scope or hedge words the sources
  never say are rejected.
Each kept hook carries the claim id the writer must cite on line 1."""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
import viral_rules
from hook_styles import clone_of_template
from two_step_script import unsupported_guarantees

PROMPT = """You write candidate opening hooks for a short true-facts reel channel for Nepali viewers, in English. PG only.
INPUT: verified claims. They are the ONLY facts you may use.
Write 10 candidate hooks, one per mechanism, in this order: question, bold claim, number, contrast, wrong belief, warning, time marker, list tease, unknown history, local stake.
RULES:
- Every hook must restate something the claims actually say, or ask an honest question about the topic. Never add a number, date, name, event, cause or scope word (only, most, first, never, every) that is not in the claims. Copy numbers digit for digit.
- Each hook opens a curiosity gap and does not give the final answer away. If a hook gives the answer away, set drop=true.
- 2 to 7 words, at most 48 characters, one sentence, no filler opener (hello, hey, welcome, today, so, okay, guys), no did you know, no engagement bait, one question mark maximum, no because.
- No digits in a hook (the opening visual cannot show numbers). Build each hook from the words of the ONE claim it restates, never mixed across claims.
Reply ONLY JSON: {"hooks":[{"n":1,"mechanism":"question","text":"...","drop":false}]}
CLAIMS:
"""
SCOPE = ('only', 'most', 'first', 'never', 'every', 'always', 'all', 'best', 'biggest', 'largest', 'smallest',
         'about', 'around', 'roughly', 'approximately', 'almost', 'nearly')


def fanout(research, run, out_path=None, max_keep=3):
    """run(prompt) is llm.run-like: returns (obj, meta) or a bare dict. Code re-checks every
    candidate against the rules the writer will actually face, against the ONE claim the
    writer will cite for the hook (GLM 2026-12-05: a global blob let claim B's words force a
    hook onto claim A, and a digit hook was born doomed under spoken_contract)."""
    import content_drift, quote_first
    claims = research.get('claims', [])
    if not claims:
        return []
    pools = {}
    for c in claims:
        qs = [q for x in c.get('sources', []) for q in (x.get('quotes') or ([x['quote']] if x.get('quote') else []))]
        pools[c['id']] = {'text': (c.get('text', '') + ' ' + ' '.join(qs)).lower(), 'quotes': qs}
    p = PROMPT + json.dumps([{'id': c.get('id'), 'text': c.get('text')} for c in claims], ensure_ascii=False)
    try:
        value = run(p)
        if isinstance(value, tuple):
            value = value[0]
        hooks = value.get('hooks') or []
    except Exception:
        return []
    kept = []
    for h in hooks:
        if not isinstance(h, dict) or h.get('drop'):
            continue
        text = (h.get('text') or '').strip()
        if not text or viral_rules.hook_errors(text) or clone_of_template(text):
            continue
        if re.search(r'\d', text):
            continue   # spoken_contract.check rejects digits in the opening; a digit hook can never survive the writer
        words = set(re.findall(r"[a-z']+", text.lower()))
        hook_content, _nums = content_drift._content_words(text)
        fit = None
        for cid, pool in pools.items():
            if all(content_drift._covered(w, pool['text']) for w in hook_content):
                fit = cid
                break
        if not fit:
            continue   # the hook's content words must come entirely from the claim it will cite
        pool_words = set(re.findall(r"[a-z']+", pools[fit]['text']))
        if any(w in words and w not in pool_words for w in SCOPE):
            continue   # scope or hedge word the cited claim's evidence never says
        if quote_first.line_supported(text, pools[fit]['quotes']):
            continue   # the writer's quote-support check (numbers, names, negation, hedges, absolutes) must pass for the cited claim
        if unsupported_guarantees([{'text': text, 'claims': []}], claims):
            continue
        kept.append({'text': text, 'mechanism': h.get('mechanism', ''), 'claim': fit})
        if len(kept) >= max_keep:
            break
    if out_path:
        Path(out_path).write_text(json.dumps({'hooks': kept, 'raw_count': len(hooks)}, ensure_ascii=False, indent=2), encoding='utf-8')
    return kept
