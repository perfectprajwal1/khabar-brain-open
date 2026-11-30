"""Bounded pre-model topic fallback. A mechanical gate is not truth approval."""
import re,sys
from pathlib import Path
from claim_disagreement import disagreements
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'validator'))
from fact_rules import check_fact
class TopicLimitStop(RuntimeError):pass

def check_candidate(fact,fetch):
 reasons=disagreements(fact.get('claims',[]))
 if reasons:return dict(ok=False,reasons=reasons,live_pages_checked=False)
 pages={}
 for s in [s for c in fact.get('claims',[]) for s in c['sources']]:
  if s['url'] in pages:continue
  try:pages[s['url']]=dict(status='ok',text=fetch(s['url']))
  except Exception as e:
   code=getattr(e,'code',None)
   if code==429 or (isinstance(code,int) and code>=500):raise TopicLimitStop('Source HTTP limit/service error %s at %s; stop run, no next topic' % (code, s['url'])) from None
   # No repeated request after a network outcome is unknown.
   if code is None:raise TopicLimitStop('Source network outcome unknown at %s (%s); stop run' % (s['url'], type(e).__name__)) from None
   return dict(ok=False,reasons=[dict(reason='source unavailable',status=code,url=s['url'])],live_pages_checked=False)
 errors=[]
 for c in fact.get('claims',[]):
  es,_=check_fact(dict(claim=c['text'],topic=fact['topic'],sources=c['sources']),pages)
  errors.extend(dict(claim_id=c['id'],reason=e) for e in es)
 return dict(ok=not errors,reasons=errors,live_pages_checked=True,scope='mechanical quote/number/ownership checks, not independent semantic approval')

def choose_ranked(ranked,facts,checker,log,max_topics=3):
 for _,fid in ranked[:max_topics]:
  try:result=checker(facts[fid])
  except TopicLimitStop as e:
   log.append(dict(topic=fid,ok=False,run_stopped=True,reasons=[str(e)]));raise
  log.append(dict(topic=fid,**result))
  if result['ok']:return fid
 return None
