"""Bounded official useAnimations catalogue/file download. Never scrapes HTML."""
import hashlib,json,re,time,urllib.request
from pathlib import Path
from urllib.parse import urlsplit
from local_lottie_pack import apply,ROOT
from lottie_check import validate
CATALOG='https://useanimations.com/icons.json'
class Stop(RuntimeError):pass
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):raise Stop('Redirect refused')
def get(url):
 p=urlsplit(url)
 if p.scheme!='https' or p.netloc!='useanimations.com' or not p.path.startswith('/icons') or p.query:raise Stop('URL outside official icon allowlist')
 try:
  with urllib.request.build_opener(NoRedirect).open(urllib.request.Request(url,headers={'User-Agent':'KhabarBrain/1.0 (animated icon downloader)'}),timeout=25) as r:
   b=r.read(2_000_001)
 except Exception as e:raise Stop('Icon request failed; no retry: '+type(e).__name__) from None
 if len(b)>2_000_000:raise Stop('Response exceeds 2MB')
 return b

def download(timeline,cache,getter=get,now=time.time):
 cache=Path(cache);cache.mkdir(parents=True,exist_ok=True)
 def cached(url):
  p=cache/(hashlib.sha256(url.encode()).hexdigest()+'.json')
  if p.exists() and now()-p.stat().st_mtime<86400:return p.read_bytes()
  b=getter(url);json.loads(b);p.write_bytes(b);return b
 raw=cached(CATALOG);catalog=json.loads(raw)
 if catalog.get('license',{}).get('name')!='MIT':raise Stop('Unexpected catalogue licence')
 icons=catalog.get('icons',[])
 if len(icons)>500:raise Stop('Unexpected catalogue size')
 entries=[];seen=set()
 for scene in timeline['scenes']:
  if scene.get('typography'):continue
  text=' '.join(re.findall(r'[a-z]+',scene.get('narration',scene.get('title','')).lower()))
  if set(text.split()) & {'not','no','never','without'}:continue
  # Exact icon title phrase only; tags never establish factual entity/action support.
  matches=[x for x in icons if x.get('title','').strip() and re.fullmatch(r'[a-z0-9-]+',x.get('id','')) and (' '+x.get('title','').lower()+' ') in (' '+text+' ')]
  if not matches:continue
  x=sorted(matches,key=lambda x:(-len(x['title']),x['id']))[0]
  if x['id'] in seen:continue
  if len(entries)>=3:raise Stop('Per-story three-download cap reached')
  url=x['lottie'];expected='https://useanimations.com/icons/'+x['id']+'.json'
  if url!=expected:raise Stop('Unexpected catalogue asset URL')
  b=cached(url);validate(b,'lottie');sha=hashlib.sha256(b).hexdigest();p=cache/(sha+'.lottie.json');p.write_bytes(b)
  entries.append(dict(id='live-'+x['id'],path=str(p.resolve()),source_url=url,creator='useAnimations contributors',license='MIT',license_path='assets/animated/useanimations/LICENSE',license_sha256=hashlib.sha256((ROOT/'assets/animated/useanimations/LICENSE').read_bytes()).hexdigest(),sha256=sha,phrases=[x['title'].lower()],meaning='Literal '+x['title']+' symbol only, not factual action/anatomy evidence',catalogue_url=CATALOG,catalogue_sha256=hashlib.sha256(raw).hexdigest(),retrieved_at_epoch=now()))
  seen.add(x['id'])
 (cache/'provenance.json').write_text(json.dumps(entries,indent=2))
 return entries

if __name__=='__main__':
 import sys
 p=Path(sys.argv[1]);t=json.loads(p.read_text());entries=download(t,p.parent/'live-icon-cache');t=apply(t,entries=entries);p.write_text(json.dumps(t,indent=2))
