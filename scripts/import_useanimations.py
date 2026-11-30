"""Import a bounded portion of the official MIT useAnimations catalogue.
Resume manually only after inspecting failures; never retries a failed request.
"""
import sys,json,time,hashlib
from pathlib import Path
from live_lottie_pack import get,CATALOG,Stop
from lottie_check import validate
ROOT=Path(__file__).resolve().parent.parent
DEST=ROOT/'assets/animated/useanimations-all'

def batch(limit=40):
 DEST.mkdir(parents=True,exist_ok=True)
 if (DEST/'STOP.json').exists():raise Stop('Prior failure recorded, manual investigation required')
 cp=DEST/'catalogue.json'
 if not cp.exists():cp.write_bytes(get(CATALOG))
 cat=json.loads(cp.read_text())
 if cat.get('license',{}).get('name')!='MIT' or len(cat['icons'])>500:raise Stop('Unexpected licence/catalogue')
 entries=[];added=0
 rejected_path=DEST/'rejected.json'
 rejected=json.loads(rejected_path.read_text()) if rejected_path.exists() else []
 rejected_ids={x['id'] for x in rejected}
 try:
  for x in cat['icons']:
   import re
   if not re.fullmatch('[a-z0-9-]+',x['id']):raise Stop('Invalid icon id')
   url='https://useanimations.com/icons/'+x['id']+'.json'
   if x['lottie']!=url:raise Stop('Unexpected asset URL')
   if x['id'] in rejected_ids:continue
   p=DEST/(x['id']+'.json')
   if not p.exists():
    if added>=limit:continue
    time.sleep(1)
    raw=get(url);added+=1
    try:validate(raw,'lottie')
    except ValueError as e:
     rejected.append({'id':x['id'],'reason':str(e),'source_url':url,'sha256':hashlib.sha256(raw).hexdigest()});rejected_path.write_text(json.dumps(rejected,indent=2));continue
    p.write_bytes(raw)
   raw=p.read_bytes();validate(raw,'lottie')
   entries.append(dict(id='ua-'+x['id'],title=x['title'],path=str(p.relative_to(ROOT)),source_url=url,page=x.get('page'),creator='useAnimations contributors',license='MIT',license_path='assets/animated/useanimations/LICENSE',sha256=hashlib.sha256(raw).hexdigest(),catalogue_sha256=hashlib.sha256(cp.read_bytes()).hexdigest(),phrases=[x['title'].lower()],meaning='Illustrative '+x['title']+' icon only, not anatomical/process evidence'))
 except Exception as e:
  (DEST/'STOP.json').write_text(json.dumps({'error_type':type(e).__name__,'added_in_batch':added}));raise
 (DEST/'manifest.json').write_text(json.dumps({'assets':entries,'total_catalogue':len(cat['icons']),'obtained':len(entries)},indent=2))
 print('Obtained',len(entries),'of',len(cat['icons']),'added',added,flush=True)

if __name__=='__main__':batch(int(sys.argv[1]) if len(sys.argv)>1 else 40)
