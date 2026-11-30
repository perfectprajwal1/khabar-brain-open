"""Bounded stock-motion discovery and reviewed-clip application for autonomous top.
Search is API-only. Provider tags never count as visual/entity/rights review.
New candidates get sampled contact sheets, never automatic review flags.
"""
import hashlib,json,os,re,subprocess,sys
from pathlib import Path
from pixabay_clips import search,rank,download
from broll_policy import plan,media_metadata
ROOT=Path(__file__).resolve().parent.parent

def literal_subject(topic):
 words=re.findall(r'[A-Za-z]+',topic.lower())
 if any(w in {'onion','onions'} for w in words):return 'onion'
 stop={'why','how','what','do','does','make','makes','you','your','the','a','an','is','are','can','fact','facts','cry'}
 return ' '.join(w for w in words if w not in stop)

def discover(timeline,out,key):
 out=Path(out);out.mkdir(parents=True,exist_ok=True)
 # Exact literal subject words, no broadening to unrelated generic imagery.
 topic=timeline.get('topic_label','');q=literal_subject(topic)
 if len(q)>100:raise ValueError('Stock query too long; no entity truncation')
 report={'query':q,'clips':[],'status':'no-key' if not key else 'pending-frame-and-rights-review','rendered':False}
 if not key or not q:
  (out/'candidates.json').write_text(json.dumps(report,indent=2));return report
 data=search(q,key,out/'cache',min_height=1280)
 for h,v in rank(data,q)[:2]:
  if h.get('type')!='film':continue
  try:c=download(h,v,out/'downloads')
  except ValueError as e:
   print('Skipped oversize/invalid Pixabay clip:',e);continue
  m=media_metadata(c['path'])
  c.update(query=q,media=m,creator=h.get('user'),provider='Pixabay',asset_id=str(h['id']),license='Pixabay Content License',file_hash=m['file_hash'])
  sheet=out/(str(h['id'])+'-contact.jpg')
  subprocess.run(['ffmpeg','-v','error','-y','-i',c['path'],'-vf','fps=1/2,scale=320:-1,tile=3x2','-frames:v','1',str(sheet)],check=True)
  c['contact_sheet']=str(sheet);report['clips'].append(c)
 if not report['clips']:
  # Fallback discovery source when Pixabay has nothing literal. Same review gates apply.
  import pexels_clips
  pkey=os.environ.get('PEXELS_API_KEY')
  if pkey:
   pdata=pexels_clips.search(q,pkey,out/'cache',min_height=1280)
   for h,v in pexels_clips.rank(pdata,q)[:2]:
    try:c=pexels_clips.download(h,v,out/'downloads')
    except ValueError as e:
     print('Skipped Pexels clip:',e);continue
    m=media_metadata(c['path'])
    c.update(query=q,media=m,creator=h.get('user'),provider='Pexels',asset_id=str(h['id']),license='Pexels License',license_url=pexels_clips.LICENSE,file_hash=m['file_hash'])
    sheet=out/('pexels-'+str(h['id'])+'-contact.jpg')
    subprocess.run(['ffmpeg','-v','error','-y','-i',c['path'],'-vf','fps=1/2,scale=320:-1,tile=3x2','-frames:v','1',str(sheet)],check=True)
    c['contact_sheet']=str(sheet);report['clips'].append(c)
 (out/'candidates.json').write_text(json.dumps(report,indent=2));return report

def reviewed_plan(request,duration):
 # Always recompute hash/media from the actual file, even for saved review.
 for c in request.get('candidates',[]):
  try:
   m=media_metadata(c['path']);c['media']=m
   if c.get('file_hash')!=m['file_hash']:c['frames_reviewed']=False;c['rights_reviewed']=False
  except Exception:c['frames_reviewed']=False
 return plan(request.get('clauses',[]),request.get('words',[]),request.get('candidates',[]),duration,request.get('topic','science'))

def composite(top,clips,out):
 if not clips:
  import shutil
  shutil.copyfile(top,out);return
 cmd=['ffmpeg','-v','error','-y','-i',str(top)];filters=[];previous='0:v'
 for i,c in enumerate(clips,1):
  a,b=float(c['start']),float(c['end']);offset=float(c.get('offset',0));cmd+=['-i',str(c['path'])]
  label=Path(out).parent/f'stock-label-{i}.txt';label.write_text('ILLUSTRATIVE STOCK / '+c['creator'])
  # Only reviewed creator values with benign printable characters may enter drawtext file.
  fpath=str(label.resolve()).replace('\\','/').replace(':','\\:').replace("'",'')
  filters.append(f'[{i}:v]trim=start={offset}:duration={b-a},setpts=PTS-STARTPTS+{a}/TB,scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960,setsar=1,drawbox=x=0:y=874:w=iw:h=86:color=black@0.75:t=fill,drawtext=textfile={fpath}:fontcolor=white:fontsize=26:x=40:y=902[c{i}]')
  filters.append(f'[{previous}][c{i}]overlay=0:0:eof_action=pass:enable=between(t\\,{a}\\,{b})[v{i}]');previous=f'v{i}'
 cmd+=['-filter_complex',';'.join(filters),'-map',f'[{previous}]','-an','-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p',str(out)]
 subprocess.run(cmd,check=True)

if __name__=='__main__':
 p=Path(sys.argv[1]);t=json.loads((p/'timeline.json').read_text())
 if len(sys.argv)>2 and sys.argv[2]=='apply':
  review=ROOT/'assets/broll/production-review.json'
  req=json.loads(review.read_text()) if review.exists() else {}
  # Reviews are timeline-specific; stale placements must never cross stories.
  digest=hashlib.sha256((p/'timeline.json').read_bytes()).hexdigest()
  if req.get('timeline_sha256')!=digest:req={}
  r=reviewed_plan(req,t['duration_s']);(p/'stock-plan.json').write_text(json.dumps(r,indent=2))
  composite(p/'top.mp4',r['clips'],p/'top-with-stock.mp4')
  credits=[f"Stock: {c['creator']} on {c.get('provider','Pixabay')} / {c['source_url']} / {c['license']} (illustrative, not event evidence)." for c in r['clips']]
  for name in ['caption.txt','asset-credits.txt']:
   f=p/name;f.write_text((f.read_text() if f.exists() else '')+'\n'+'\n'.join(credits))
  print('Reviewed stock clips composited:',len(r['clips']))
 else:
  r=discover(t,p/'stock',os.environ.get('PIXABAY_API_KEY'));print('Stock candidates:',len(r['clips']),'; no new candidate is auto-cleared')
