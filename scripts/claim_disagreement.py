"""Conservative numerical disagreement guard, not a semantic fact checker.
A claim containing a number is blocked when supporting quote number sets differ,
including a source expressing an extra range endpoint. Human review may find
benign extra numbers; this guard never silently narrows a range.
"""
import re
NUMWORDS='one two three four five six seven eight nine ten eleven twelve hundred thousand million billion'.split()
def signature(text):
 t=text.lower();out=set(re.findall(r'\d+(?:[.,]\d+)*',t))
 return out|{w for w in NUMWORDS if re.search(r'\b'+w+r'\b',t)}
def disagreements(claims):
 errors=[]
 for c in claims:
  text=c.get('text',c.get('claim',''))
  if not signature(text):continue
  quotes=[' '.join(s.get('quotes',[]) or [s.get('quote','')]) for s in c.get('sources',[])]
  sets=[signature(q) for q in quotes]
  if len(sets)>=2 and any(x!=sets[0] for x in sets[1:]):
   errors.append(dict(claim_id=c.get('id'),reason='supporting quote numerical sets/range endpoints differ; do not state this numerical claim',source_number_sets=[sorted(x) for x in sets]))
 return errors
