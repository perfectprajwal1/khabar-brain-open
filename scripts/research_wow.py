"""Wow/funny pick and Nepali translation for idea cards. Separate new script, edits no brain file.
llm is injected: llm(prompt) -> str. In a run, pass a function backed by the free chain (GLM/Gemini); tests pass a fake.
Output: Nepali idea cards for the brain to read. Nothing is posted or written to reserve.json."""
import json, re

SCORE_PROMPT = """Score each fact 1-10 for how surprising, weird or funny it is to a general Nepali audience (10 = people say "no way").
Boring technical sentences (gene sequences, lab methods, accession numbers) score 1. Return ONLY JSON: {{"scores": [n, ...]}} in the same order.
Facts:
{items}"""

NE_PROMPT = """Translate into simple, natural spoken Nepali (Devanagari) for a 30 second reel. Keep every number and the source name exactly as given.
Do not add facts. Return ONLY JSON: {{"ne": "..."}}
Text: {text}"""

DEV = re.compile(r'[\u0900-\u097F]')


def _json(s):
    m = re.search(r'\{.*\}', s, re.S)
    return json.loads(m.group(0)) if m else {}


def score_cards(cards, llm, min_score=7):
    if not cards:
        return []
    items = '\n'.join('%d. %s' % (i + 1, c['claim'] if 'claim' in c else c['text']) for i, c in enumerate(cards))
    try:
        sc = _json(llm(SCORE_PROMPT.format(items=items))).get('scores', [])
    except Exception:
        return []          # no score, no pick: never admit unscored cards
    out = []
    for c, s in zip(cards, sc):
        if isinstance(s, (int, float)) and s >= min_score:
            out.append(dict(c, wow=s))
    return out


def to_nepali(card, llm):
    try:
        ne = _json(llm(NE_PROMPT.format(text=card['text']))).get('ne', '').strip()
    except Exception:
        return None
    if not DEV.search(ne):
        return None
    for n in re.findall(r'\d[\d,.]*', card['text']):   # digits must survive (Latin or Devanagari)
        dn = n.translate(str.maketrans('0123456789', '०१२३४५६७८९'))
        if n not in ne and dn not in ne:
            return None
    return dict(card, text_ne=ne, lang='ne')


def make_ne_cards(cards, llm, min_score=7):
    return [x for x in (to_nepali(c, llm) for c in score_cards(cards, llm, min_score)) if x]
