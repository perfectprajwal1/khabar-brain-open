"""Day 3: choose the next fact ONLY from the approved pack, by a fixed shareability rubric (no model needed).
Score 0-10: surprise (number or reversal in the claim), brevity (claim words), visual (has a card spec),
evidence (claims with 2 quotes), recency (not used in the last runs). Used ids come from --used a,b."""
import json, re, sys
from pathlib import Path
PACK = Path(__file__).resolve().parent.parent / 'assets/facts/fact_pack.json'
def score(f, used):
    claims = f.get('claims', [])
    text = f['claim']
    s = {}
    s['surprise'] = 3 if re.search(r'\d', text) else 0
    s['surprise'] += 2 if re.search(r'\b(more than|longer than|opposite|only|never|hotter|faster|fewer)\b', text, re.I) else 0
    s['brevity'] = 2 if len(text.split()) <= 14 else 1 if len(text.split()) <= 22 else 0
    s['visual'] = 1 if f.get('card') else 0
    s['evidence'] = min(2, max(0, len(claims) - 1))
    s['fresh'] = -5 if f['id'] in used else 0
    return sum(s.values()), s
def pick(used=()):
    facts = json.loads(PACK.read_text())
    facts = facts.get('facts', facts)
    ranked = sorted(((score(f, set(used))[0], f['id']) for f in facts), key=lambda x: (-x[0], x[1]))
    return ranked
if __name__ == '__main__':
    used = sys.argv[sys.argv.index('--used') + 1].split(',') if '--used' in sys.argv else []
    r = pick(used)
    for sc, i in r: print(sc, i)
    print('PICK', r[0][1])
