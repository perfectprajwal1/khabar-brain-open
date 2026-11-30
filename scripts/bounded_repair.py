"""Bounded output repair only. Provider/network/voice failures are never retries here."""
import json
from pathlib import Path
class StageRejected(Exception):pass
MAX_REPAIRS=3
MAX_TOTAL_CALLS=12
CALLS=0

def generate(stage,prompt,request,validate,normalize=lambda x:x,log_path=None,max_repairs=MAX_REPAIRS):
 global CALLS
 feedback=[];history=[];seen=[]
 def record():
  if log_path:
   p=Path(log_path);existing=json.loads(p.read_text()) if p.exists() else []
   existing.append({'stage':stage,'attempts':history,'total_calls':CALLS});p.write_text(json.dumps(existing,indent=2))
 for attempt in range(max_repairs+1):
  if CALLS>=MAX_TOTAL_CALLS:
   record();raise StageRejected('Global12 text-generation-call budget exhausted')
  revised=prompt
  if feedback:revised+='\nREPAIR ATTEMPT '+str(attempt)+': Previous output was rejected for these exact checks. Fix only the output, never relax checks or add unsupported facts. Return the original JSON schema.\n'+json.dumps(feedback)[:900]
  CALLS+=1
  # request errors deliberately propagate. Never replay a provider limit or unknown call.
  try:value,meta=request(revised)
  except Exception as e:
   history.append({'attempt':attempt,'status':'request-error-stop','error_type':type(e).__name__});record();raise
  try:
   value=normalize(value);errors=validate(value)
  except (TypeError,KeyError,ValueError,AttributeError) as e:
   errors=['Output schema error: '+type(e).__name__] # do not send private traceback to provider
  if not errors:
   history.append({'attempt':attempt,'status':'passed'});record();return value,meta
  for e in errors:
   e=str(e)
   if e not in seen:seen.append(e)
  feedback=list(seen);history.append({'attempt':attempt,'status':'rejected','reasons':[str(e) for e in errors]})
 record();raise StageRejected(stage+' rejected after initial attempt plus'+str(max_repairs)+' repairs: '+'; '.join(feedback))
