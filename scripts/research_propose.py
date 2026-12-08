"""Propose-then-verify. The LLM only PROPOSES; a true-weird claim is admitted only if a major/.gov page sentence backs it (research_dyk.card_for + true_weird_ok).
Fiction lines are proposed and pass the mechanical fiction gate. llm is injected: llm(prompt)->str. Dry run."""
import sys, json, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import research_cards as rc
import research_dyk as dyk

TRUE_PROMPT = """Propose {n} weird, surprising or funny TRUE facts about nature, animals, space, the human body, food, or technology that a general audience would say "no way" to. Not politics, religion, health advice, people, films or games.
Each must have a Wikipedia article title for its subject. Avoid: {avoid}.
Return ONLY JSON: {{"items": [{{"title": "Wikipedia article title", "claim": "one plain factual sentence"}}]}}"""

FICTION_PROMPT = """Write {n} short funny or wondrous "what if" lines, each starting with "Imagine if" or "In a world where". No digits, no real people, no politics or religion, harmless. 10-30 words each.
Return ONLY JSON: {{"items": ["..."]}}"""


def _items(s):
    m = re.search(r'\{.*\}', s, re.S)
    return json.loads(m.group(0)).get('items', []) if m else []


def true_cards(llm, n=15, avoid='', fetch=None, extlinks=None, pause=0.4):
    funnel = {'proposed': 0, 'verified': 0}; cards = []
    try:
        items = _items(llm(TRUE_PROMPT.format(n=n, avoid=avoid or 'none')))
    except Exception:
        return cards, funnel
    for it in items:
        if not isinstance(it, dict) or not it.get('title') or not it.get('claim'):
            continue
        funnel['proposed'] += 1
        h = {'title': it['title'], 'hook': it['claim']}
        if not dyk.hook_ok(h):
            continue
        c, _ = dyk.card_for(h, fetch=fetch, extlinks=extlinks, pause=pause)
        if c:
            funnel['verified'] += 1; cards.append(c)
    return cards, funnel


def fiction_cards(llm, n=10, avoid_text=()):
    funnel = {'proposed': 0, 'passed_gate': 0}; cards = []; seen = set(avoid_text)
    try:
        items = _items(llm(FICTION_PROMPT.format(n=n)))
    except Exception:
        return cards, funnel
    for t in items:
        if not isinstance(t, str):
            continue
        funnel['proposed'] += 1
        if t in seen or not rc.fiction_ok(t)[0]:
            continue
        seen.add(t); funnel['passed_gate'] += 1; cards.append(rc.make_fiction_card(t))
    return cards, funnel
