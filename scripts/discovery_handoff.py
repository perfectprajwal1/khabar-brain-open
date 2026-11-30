"""Turn discovery leads into blocked evidence work, never source-pack facts.
No automatic script/voice from a headline. Requires explicit two-org evidence.
"""
import json,argparse
from pathlib import Path
from urllib.parse import urlsplit

def handoff(discovery):
 candidates=[]
 for lead in discovery.get('candidates',[])[:3]:
  candidates.append(dict(topic=lead['title'],lead_url=lead['url'],publisher=lead['publisher'],status='blocked',block_reason='second independent organisation and full-page claim evidence not yet supplied',claims=[],required_fields=['claim text','two independent organisation IDs','full-page text hashes','verbatim quotes and context','range/unit/qualifier agreement','semantic support review']))
 return dict(status='blocked' if candidates else 'no_leads',candidates=candidates,voice_allowed=False,render_allowed=False)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('discovery',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.write_text(json.dumps(handoff(json.loads(a.discovery.read_text())),indent=2))
