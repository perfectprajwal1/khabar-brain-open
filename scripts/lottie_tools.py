"""Safe local JSON/dotLottie handling and color edits. Standard library only."""
import io,json,zipfile,hashlib,urllib.request
from pathlib import Path
from urllib.parse import urlparse
HOSTS={'raw.githubusercontent.com','assets-v2.lottiefiles.com'}
def load(path):
 raw=Path(path).read_bytes()
 if raw[:2]==b'PK':
  z=zipfile.ZipFile(io.BytesIO(raw));names=[n for n in z.namelist() if n.startswith('animations/') and n.endswith('.json')]
  if len(names)!=1:raise ValueError('Choose a single animation explicitly')
  i=z.getinfo(names[0])
  if i.file_size>5000000:raise ValueError('Animation too large')
  raw=z.read(names[0])
 d=json.loads(raw)
 if not all(k in d for k in ('layers','fr','ip','op')):raise ValueError('Not a Lottie animation')
 if any(a.get('p') or a.get('u') for a in d.get('assets',[])):raise ValueError('External assets unsupported')
 return d

def recolor(data,hex_color):
 color=hex_color.lstrip('#')
 if len(color)!=6:raise ValueError('Need RGB hex')
 rgba=[int(color[i:i+2],16)/255 for i in (0,2,4)]+[1]
 def walk(x):
  if isinstance(x,dict):
   if x.get('ty') in ('st','fl') and isinstance(x.get('c',{}).get('k'),list) and not x['c'].get('a'):x['c']['k']=rgba[:]
   for v in x.values():walk(v)
  elif isinstance(x,list):
   for v in x:walk(v)
 walk(data);return data

def fetch(url,dest,license_url,creator):
 if urlparse(url).scheme!='https' or urlparse(url).hostname not in HOSTS:raise ValueError('Unreviewed host')
 if not license_url or not creator:raise ValueError('Provenance required')
 with urllib.request.urlopen(url,timeout=30) as r:
  if urlparse(r.url).hostname not in HOSTS:raise ValueError('Unexpected redirect')
  raw=r.read(5000001)
 if len(raw)>5000000:raise ValueError('File too large')
 p=Path(dest);p.write_bytes(raw)
 load(p)
 p.with_suffix(p.suffix+'.provenance.json').write_text(json.dumps(dict(url=url,license=license_url,creator=creator,sha256=hashlib.sha256(raw).hexdigest()),indent=2))
