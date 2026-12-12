"""Two-step source-ledger checks and narrow unsupported-guarantee blockers."""
import re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'validator'))
from fact_rules import check_fact,required_sources,single_nasa
from strict_evidence import full_quote_support

def validate_ledger(ledger,pages,paraphrase=None,path='reserve'):
 # paraphrase=True (discovered-fact path only, pk 2026-12-04 'Yes lose' via main):
 # full_quote_support_paraphrase replaces the contiguous verbatim run inside each
 # source's quote with an ordered token match; negation/numbers/units stay strict.
 # Everything else - check_fact per claim, source counts, preview split - unchanged.
 errors=[];claims=ledger.get('claims',[])
 if not 2<=len(claims)<=8:errors.append('Need2-8 distinct supported claims; never pad facts')
 ids=[c.get('id') for c in claims]
 if len(set(ids))!=len(ids):errors.append('Duplicate claim IDs')
 seen=set();pg={p['url']:{'status':'ok','text':p['text']} for p in pages}
 for c in claims:
  key=re.sub(r'\W+',' ',c.get('text','').lower()).strip()
  if key in seen:errors.append('Duplicate fact')
  seen.add(key)
  sources=c.get('sources',[])
  if any(s.get('url') not in pg for s in sources):errors.append('New URL outside fetched source pages')
  # 2026-12-11: a claim's sources carry its quotes either as `quote` (evidence-ledger shape) or as `quotes`
  # (pack and discovery shape). Reading only `quote` fed the gate empty strings for every pack claim, and the
  # refusal read as a paraphrase failure ("ordered proposition tokens missing") on material that verifies.
  # Same gate, given the claim's real quotes.
  e,_=check_fact({'topic':ledger.get('topic',''),'claim':c.get('text',''),'sources':[{'org':s.get('publisher',''),'url':s.get('url',''),'quotes':_source_quotes({'sources':[s]})} for s in sources]},pg,path=path)
  from strict_evidence import full_quote_support,full_quote_support_paraphrase
  # 2026-12-12: paraphrase=None means "ask the lane switch"; an explicit True/False still wins, so old callers are
  # unchanged and the whole run follows one env var, KB_EVIDENCE_LANE.
  if paraphrase is None:
   import fact_rules as _fr
   paraphrase = _fr.evidence_lane() == 'paraphrase'
  support=(lambda c,q,min_quotes=2: full_quote_support_paraphrase(c,q,min_quotes=min_quotes,allow_reorder=True,topic=ledger.get('topic',''))) if paraphrase else full_quote_support
  _quotes=[q for s in sources for q in _source_quotes({'sources':[s]})]
  e+=support(c.get('text',''),_quotes,min_quotes=(1 if single_nasa(sources) else required_sources(c.get('text',''))))
  from preview_policy import split
  from fact_rules import numbers
  e,w=split(e,numeric=bool(numbers(c.get('text',''))),context='evidence')
  ledger.setdefault('preview_warnings',[]).extend(str(c.get('id'))+': '+x for x in w)
  errors.extend(str(c.get('id'))+': '+x for x in e)
 return errors

def _source_quotes(c):
 # Claim sources carry either quote (string, evidence-ledger shape) or quotes (list,
 # discovery/pack shape). Both are the claim's own verified evidence. One reader, shared.
 from source_quotes import claim_quotes
 return claim_quotes(c)

def quote_support_errors(lines,claims,paraphrase=False):
 # GLM 2026-12-05 (pk: "Ask glm how to fix it for any new reel in future"): the writer and
 # the humanizer now face the SAME per-cited-claim quote-support check. paraphrase=True
 # (discovered-fact path) uses quote_first.line_supported: strict on numbers, units, dates,
 # names, negation, hedges and absolutes; relaxed on filler and word order. paraphrase=False
 # (pack path) uses strict_evidence.full_quote_support(min_quotes=1): the near-verbatim
 # ordered-proposition rule. Nothing is loosened: this is the humanizer's existing rule,
 # applied at the writer too, so unsupported words are repaired while the topic still has
 # call budget instead of killing the story at the humanizer fallback (2026-12-04 private
 # run 47374278688 M01: writer-added 'only', 'first', 'about', 'Earth').
 errs=[];byid={c['id']:c for c in claims}
 for l in lines:
  for cid in l.get('claims',[]):
   c=byid.get(cid)
   if not c:continue
   quotes=_source_quotes(c)
   if paraphrase:
    import quote_first
    errs+=['line %s quote support: %s'%(l.get('n','?'),e) for e in quote_first.line_supported(l['text'],quotes)]
   else:
    from strict_evidence import full_quote_support
    errs+=['line %s quote support: %s'%(l.get('n','?'),e) for e in full_quote_support(l['text'],quotes,min_quotes=1)]
 return errs

def unsupported_guarantees(lines,claims):
 errors=[];byid={c['id']:c['text'].lower() for c in claims}
 for line in lines:
  t=line['text'].lower();support=' '.join(byid.get(i,'') for i in line.get('claims',[]))
  if 'garlic' in t and re.search(r"without (?:crying|tears)|won.t (?:cry|tear)|cannot (?:cry|tear)|can.t (?:cry|tear)",t):errors.append('Garlic chemical difference does not support a no-tears guarantee')
  for term in ['always','never','guaranteed','everyone','completely','totally']:
   if re.search(r'\b'+term+r'\b',t) and not re.search(r'\b'+term+r'\b',support):errors.append('Unsupported stronger scope: '+term)
 return errors

def ledger_prompt(topic,pages,blocked,bank=None,anchors=None):
 import json
 from fetched_quote_bank import quote_bank,compact_bank
 bank=bank if bank is not None else compact_bank(quote_bank(pages),topic)
 compact={k:{'publisher':v['publisher'],'quote':v['quote']} for k,v in bank.items()}
 anchor_note=''
 if anchors:
  anchor_note='VERIFIED CROSS-SOURCE SPANS: each word sequence below appears verbatim in 2 or more fetched sources. Write every claim by restating one of these spans closely, in the same words where possible; a claim about a number MUST restate a span containing that number. '+json.dumps([a['text'] for a in anchors],ensure_ascii=False)+' '
 return anchor_note+"""Pick2-8 distinct factual propositions ONLY from this fetched quote bank. Prefer4-6 when the bank supports them; never pad facts. Plain facts need ONE quote_id from a strong source (official/primary organisation, university, Wikipedia, or reputable science publication). Any number or number-word claim needs TWO quote_ids from independent publishers/owner groups, BOTH supporting the exact quantity/unit/scope. Prefer copying one short complete supported sentence for a plain claim rather than making unsupported paraphrases. NEVER supply quote text, sources or URLs. Negation, action and scope must match; never invent facts to fill count. If fewer than2 claims are supported, return insufficient_evidence=true. JSON only: {"topic":"...","claims":[{"id":"c1","text":"...","quote_ids":["p0s1"]}],"insufficient_evidence":false}.
"""+json.dumps({'topic':topic,'do_not_state':blocked,'quote_bank':compact},ensure_ascii=False,separators=(',',':'))

_SPELLED=set('two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million billion point half dozen century decade'.split())
def digit_drift(lines,claims):
 """A factual line must keep numbers as digits exactly as its cited claims write them (pk 2026-11-29: the writer spelled out 9.5 as nine point five and 1556 as the sixteenth century). Spelled forms that also appear in the cited text are allowed (a quarter of each year)."""
 import re
 by_id={c.get('id'):c for c in claims}
 errs=[]
 for l in lines:
  cids=l.get('claims') or []
  if not cids:continue
  pool=' '.join((by_id.get(c) or {}).get('text','') for c in cids).lower()
  if not re.search(r'\d',pool):continue
  allowed=set(re.findall(r'[a-z]+',pool))
  words=set(re.findall(r'[a-z]+',l.get('text','').lower()))
  hit=sorted((words&_SPELLED)-allowed)
  if hit:errs.append('line %s spells numbers as words (%s); keep digits exactly as the quotes write them'%(l.get('n'),', '.join(hit)))
 return errs
