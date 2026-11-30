"""Manual preview candidates only. One cached Pixabay query, at most two files."""
import os,sys,json,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pixabay_clips import search,download
out=Path('night-stock');out.mkdir(exist_ok=True)
data=search('night lightning',os.environ['PIXABAY_API_KEY'],out/'cache',min_height=1080)
candidates=[]
for h in data.get('hits',[]):
 if h.get('type')!='film':continue
 versions=[v for v in h.get('videos',{}).values() if v.get('url') and v.get('height',0)>=1280 and v.get('width',0)>=1920 and 0<v.get('size',0)<=80000000]
 if versions:candidates.append((h,min(versions,key=lambda v:v['size'])))
clips=[]
for h,v in candidates[:2]:
 d=download(h,v,out/'downloads');d['api_type']=h.get('type');d['creator']=h.get('user');d['width']=v['width'];d['height']=v['height'];d['duration']=h.get('duration');clips.append(d)
(out/'review.json').write_text(json.dumps(dict(clips=clips,notice='Pending visual and rights review; no automatic render approval'),indent=2))
print('Downloaded candidates:',len(clips))
