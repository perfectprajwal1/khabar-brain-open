"""Bounded output repair only. Provider/network/voice failures are never retries here."""
import json,os
from pathlib import Path
class StageRejected(Exception):pass

def note(msg):
 # Every quiet fallback in this file announces itself (main 2026-12-10): a validator that crashed inside a repair
 # attempt used to surface only as 'Output schema error: TypeError', which hid a real bug for a whole afternoon.
 print('bounded_repair: '+str(msg)[:400],flush=True)
MAX_REPAIRS=3
MAX_TOTAL_CALLS=12
# 2026-12-16 (pk via main, 'make it run'): 3 calls is sized for the reserve path, where the evidence gate
# usually rejects before the writer. On the news path the gate admits and the writer has to converge:
# measured on run 49804282377 (news-69025662), one story spent hook 1 + script 1 + humanizer 1 with two
# repairs = 5 calls and needed a 6th, so news gets 7 (6 measured plus one) and the reserve keeps 3.
TOPIC_CALL_BUDGET=int(os.environ.get('TOPIC_CALL_BUDGET') or (7 if (os.environ.get('KB_NEWS_PATH') or 'reserve') == 'news' else 3))
CALLS=0
_TOPIC_START=None

def begin_topic():
 # Per-topic allowance, set before a topic's first model stage (GLM consult, applied on main's instruction 2026-12-02 within existing authority):
 # one bad topic can never eat the run's budget; hitting the cap skips the topic.
 global _TOPIC_START
 _TOPIC_START=CALLS

def topic_calls():
 return 0 if _TOPIC_START is None else CALLS-_TOPIC_START

def spend(stage):
 # 2026-12-12 (audit): a model call made directly with llm.run (the emotion-key ask, the pre-voice repair) was invisible
 # to this budget, so the topic allowance could be exceeded without the counter noticing. Every text-generation call
 # goes through here, and a call the budget cannot afford is refused before it is made.
 global CALLS
 if CALLS>=MAX_TOTAL_CALLS:
  raise StageRejected('Global'+str(MAX_TOTAL_CALLS)+' text-generation-call budget exhausted')
 if _TOPIC_START is not None and topic_calls()>=TOPIC_CALL_BUDGET:
  raise StageRejected('Topic'+str(TOPIC_CALL_BUDGET)+' text-generation-call budget exhausted; topic skipped so later topics keep their allowance')
 CALLS+=1
 return CALLS

def generate(stage,prompt,request,validate,normalize=lambda x:x,log_path=None,max_repairs=MAX_REPAIRS):
 global CALLS
 feedback=[];history=[];seen=[];value=None
 def record():
  if log_path:
   p=Path(log_path);existing=json.loads(p.read_text()) if p.exists() else []
   existing.append({'stage':stage,'attempts':history,'total_calls':CALLS});p.write_text(json.dumps(existing,indent=2))
 for attempt in range(max_repairs+1):
  if CALLS>=MAX_TOTAL_CALLS:
   record();raise StageRejected('Global12 text-generation-call budget exhausted')
  if _TOPIC_START is not None and topic_calls()>=TOPIC_CALL_BUDGET:
   record();raise StageRejected('Topic'+str(TOPIC_CALL_BUDGET)+' text-generation-call budget exhausted; topic skipped so later topics keep their allowance')
  revised=prompt
  # GLM 2026-12-05: cap raised 900->3500 so every rejected word reaches the model (short error strings already name them; the cap was the only thing hiding them)
  if feedback:revised+='\nREPAIR ATTEMPT '+str(attempt)+': Previous output was rejected for these exact checks. Fix only the output, never relax checks or add unsupported facts. Return the original JSON schema.\n'+json.dumps(feedback)[:3500]
  CALLS+=1
  # request errors deliberately propagate. Never replay a provider limit or unknown call.
  try:value,meta=request(revised)
  except Exception as e:
   history.append({'attempt':attempt,'status':'request-error-stop','error_type':type(e).__name__});record();raise
  try:
   value=normalize(value);errors=validate(value)
  except (TypeError,KeyError,ValueError,AttributeError) as e:
   note('validator crashed in stage '+stage+' on attempt '+str(attempt)+': '+type(e).__name__+': '+str(e)[:240])
   errors=['Output schema error: '+type(e).__name__+': '+str(e)[:200]] # do not send private traceback to provider
  if not errors:
   history.append({'attempt':attempt,'status':'passed'});record();return value,meta
  for e in errors:
   e=str(e)
   if e not in seen:seen.append(e)
  feedback=list(seen);history.append({'attempt':attempt,'status':'rejected','reasons':[str(e) for e in errors]})
 record()
 _e=StageRejected(stage+' rejected after initial attempt plus'+str(max_repairs)+' repairs: '+'; '.join(feedback))
 _e.value=value   # the last rejected output, for per-line salvage (pk 2026-12-05 'do best')
 raise _e


def salvage(original_lines, last_value, validate, match_by_n=False):
 # Per-line rescue for a rejected stage (pk 2026-12-05 'do best', GLM per-line fallback):
 # a candidate line is kept only when the WHOLE mix still passes the stage's own validator;
 # failing lines revert to the original. No model calls; nothing the validator rejects survives.
 if not isinstance(last_value, dict):
  return None, 0
 cand = last_value.get('lines')
 if not isinstance(cand, list):
  return None, 0
 if match_by_n:
  # A humanizer that merged or split lines is rejected as a whole, but its good rewrites are still usable:
  # pair each candidate with the ORIGINAL line that carries the same n and keep only the pairs that pass.
  # Nothing is loosened - the mix is still re-validated after every swap.
  by_n = {c.get('n'): c for c in cand if isinstance(c, dict)}
  cand = [by_n.get(l.get('n')) for l in original_lines]
  if not any(cand):
   return None, 0
 elif len(cand) != len(original_lines):
  return None, 0
 mix = [dict(l) for l in original_lines]; kept = 0
 for i, line in enumerate(cand):
  if not isinstance(line, dict):
   continue
  trial = list(mix); trial[i] = dict(line)
  try:
   bad = validate({'lines': trial})
  except Exception as e:
   note('salvage: validator crashed on line '+str(i+1)+': '+type(e).__name__+': '+str(e)[:200])
   bad = ['validator error']
  if not bad:
   mix = trial; kept += 1
 return ({'lines': mix}, kept) if kept else (None, 0)
