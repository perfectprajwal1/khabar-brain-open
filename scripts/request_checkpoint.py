"""Durable local per-run request guard. Unknown outcomes never replay.
Persistence across runners requires restoring this directory first; not automatic.
"""
import hashlib,json,os
from pathlib import Path
class UnknownOutcome(RuntimeError):pass
class Checkpoints:
 def __init__(self,root):self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True)
 def run(self,key,operation):
  path=self.root/(hashlib.sha256(key.encode()).hexdigest()+'.json')
  if path.exists():
   old=json.loads(path.read_text())
   if old['state']=='complete':return old['result']
   raise UnknownOutcome('Checkpoint not complete; do not reissue request')
  def save(data):
   tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data));os.replace(tmp,path)
  save(dict(state='request-sent',key_hash=path.stem))
  try:result=operation()
  except Exception as e:
   save(dict(state='blocked' if getattr(e,'code',None) else 'unknown-outcome',error_type=type(e).__name__));raise
  save(dict(state='complete',result=result));return result
