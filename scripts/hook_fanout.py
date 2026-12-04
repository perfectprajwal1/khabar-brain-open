"""Hook fan-out (GLM plan part 4, pk 2026-12-04 'fix'): candidate hooks BEFORE the writer runs.

Input is the VERIFIED research ledger only; the model picks wording and mechanism, facts stay the
ledger's. Code re-checks every candidate: the model's own drop flag, the writer's own drift rule (4+ letter words must appear in the claims or quotes), viral_rules.hook_errors, the
Hook-book clone check, a hard digit rule (every number in a hook exists in the claims) and the
unsupported-absolute check. Returns ranked hooks, or [] which means: writer runs as before.
Never loosens a check: the chosen hook is still a script line under every writer check."""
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
Reply ONLY JSON: {"hooks":[{"n":1,"mechanism":"question","text":"...","drop":false}]}
CLAIMS:
"""
SCOPE = ('only', 'most', 'first', 'never', 'every', 'always', 'all', 'best', 'biggest', 'largest', 'smallest')


def fanout(research, run, out_path=None, max_keep=3):
    """run(prompt) is llm.run-like: returns (obj, meta) or a bare dict."""
    claims = research.get('claims', [])
    if not claims:
        return []
    quotes = [q for c in claims for x in c.get('sources', []) for q in (x.get('quotes') or ([x['quote']] if x.get('quote') else []))]
    blob = ' '.join([c.get('text', '') for c in claims] + quotes).lower()
    blob_words = set(re.findall(r"[a-z']+", blob))
    claim_digits = set(re.findall(r'\d+(?:\.\d+)?', blob))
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
        if set(re.findall(r'\d+(?:\.\d+)?', text)) - claim_digits:
            continue
        words = set(re.findall(r"[a-z']+", text.lower()))
        if any(len(w) >= 4 and w not in blob_words for w in words):   # EXACT word match: the writer's drift check has no stemming (live run 2026-12-04: 'changes' vs 'change' burned the topic's call budget)
            continue   # same drift rule the writer faces: content words must come from the cited claims and quotes
        if any(w in words and not re.search(r'\b' + w + r'\b', blob) for w in SCOPE):
            continue   # scope word the claims do not say
        if unsupported_guarantees([{'text': text, 'claims': []}], claims):
            continue
        kept.append({'text': text, 'mechanism': h.get('mechanism', '')})
        if len(kept) >= max_keep:
            break
    if out_path:
        Path(out_path).write_text(json.dumps({'hooks': kept, 'raw_count': len(hooks)}, ensure_ascii=False, indent=2), encoding='utf-8')
    return kept
