"""Evidence schema adapter. Mechanical clearance is not truth approval."""
import hashlib
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"validator"))
from fact_rules import owner
from topic_gate import check_candidate

def evaluate(fact,fetch):
 pages={}
 def capture(url):
  text=fetch(url);pages[url]=text;return text
 check=check_candidate(fact,capture);claims=[]
 for c in fact.get('claims',[]):
  errors=[x for x in check['reasons'] if not isinstance(x,dict) or x.get('claim_id') in (None,c['id'])]
  supports=[]
  for s in c['sources']:
   text=pages.get(s['url']);supports.append(dict(organisation_id=owner(s['url']),publisher=s.get('org'),url=s['url'],quotes=s.get('quotes',[]),content_sha256=hashlib.sha256(text.encode()).hexdigest() if text else None,page_checked=text is not None))
  claims.append(dict(id=c['id'],text=c['text'],status='blocked' if errors or not check['ok'] else 'mechanically_cleared',semantic_status='unreviewed',supports=supports,reasons=errors))
 return dict(topic=fact['topic'],ok=check['ok'],status='blocked' if not check['ok'] else 'mechanically_cleared',semantic_status='unreviewed',claims=claims,limits='quote membership, numerical signature and ownership checks do not establish entailment or truth')
