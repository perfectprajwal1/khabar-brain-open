"""Bounded pinned Fluent subject lookup/download. Opt-in, no workflow wiring yet."""
import hashlib,json,re,urllib.request,urllib.parse
from pathlib import Path
PIN='daa0365c09795789ed2bc6e8b228c97736cb6669'
ROOT=Path(__file__).resolve().parent.parent
MAX_FILES=3
MAX_BYTES=8*1024*1024
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**kw):raise ValueError('Redirect refused')
def fetch(url,limit):
 req=urllib.request.Request(url,headers={'User-Agent':'KhabarBrain/1.0'})
 with urllib.request.build_opener(NoRedirect).open(req,timeout=25) as r:data=r.read(limit+1)
 if len(data)>limit:raise ValueError('Download exceeds cap')
 return data
def words(s):return re.findall(r'[a-z]+|[0-9]+',s.lower())
def select(text,entries):
 tokens=words(text)
 if set(tokens)&{'no','not','never','without'} or re.search(r"\b(?:doesn't|isn't|can't)\b",text.lower()):return []
 joined=' '+' '.join(tokens)+' '
 return sorted([e for e in entries if ' '+' '.join(words(e['subject']))+' ' in joined],key=lambda e:(-len(words(e['subject'])),e['subject']))[:MAX_FILES]
def retrieve(entry,cache,get=fetch):
 # Paths come only from the checked-in pinned tree, not arbitrary model output.
 catalog=json.loads((ROOT/'assets/animated/fluent/catalogue.json').read_text())
 if entry not in catalog['assets'] or catalog['commit']!=PIN:raise ValueError('Unpinned asset')
 cache=Path(cache);cache.mkdir(parents=True,exist_ok=True)
 name=entry['subject'].lower().replace(' ','-');target=cache/(name+'.png');meta=cache/(name+'.json')
 if target.exists() and meta.exists():
  m=json.loads(meta.read_text())
  if m.get('commit')!=PIN or hashlib.sha256(target.read_bytes()).hexdigest()!=m.get('sha256'):raise ValueError('Cache integrity mismatch')
  return target,m
 raw='https://raw.githubusercontent.com/microsoft/fluentui-emoji-animated/'+PIN+'/'+urllib.parse.quote(entry['path'],safe='/')
 pointer=get(raw,2048)
 if hashlib.sha1(b'blob '+str(len(pointer)).encode()+b'\0'+pointer).hexdigest()!=entry['git_blob_sha']:raise ValueError('Pointer blob hash mismatch')
 match=re.fullmatch(rb'version https://git-lfs.github.com/spec/v1\noid sha256:([0-9a-f]{64})\nsize ([0-9]+)\n?',pointer)
 if not match:raise ValueError('Expected pinned LFS pointer')
 size=int(match[2]);oid=match[1].decode()
 if size>MAX_BYTES:raise ValueError('LFS object exceeds cap')
 url='https://media.githubusercontent.com/media/microsoft/fluentui-emoji-animated/'+PIN+'/'+urllib.parse.quote(entry['path'],safe='/')
 data=get(url,MAX_BYTES)
 if len(data)!=size or hashlib.sha256(data).hexdigest()!=oid:raise ValueError('LFS size/hash mismatch')
 if not data.startswith(b'\x89PNG\r\n\x1a\n'):raise ValueError('Not PNG')
 from PIL import Image
 import io
 image=Image.open(io.BytesIO(data))
 if image.size!=(256,256) or not 2<=image.n_frames<=120:raise ValueError('Unsupported animation dimensions/frame count')
 timing=[]
 for i in range(image.n_frames):
  image.seek(i);d=image.info.get('duration',0)
  if not 0<d<=1000:raise ValueError('Unsupported native timing')
  timing.append(d)
 m={'subject':entry['subject'],'commit':PIN,'source_url':url,'sha256':oid,'size':size,'license':'MIT','creator':'Microsoft','license_path':'assets/animated/fluent/LICENSE','frames':image.n_frames,'durations_ms':timing}
 target.write_bytes(data);meta.write_text(json.dumps(m,indent=2));return target,m

def prepare(text,cache,get=fetch):
 entries=json.loads((ROOT/'assets/animated/fluent/catalogue.json').read_text())['assets']
 selected=select(text,entries)
 # No retries or fallback on any error, caller must stop the affected preparation.
 return [retrieve(e,cache,get) for e in selected]
