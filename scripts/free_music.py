"""Free background bed, bounded downloads and exact attribution. No paid provider.
Preferred source: hand-reviewed Pixabay Music tracks pinned in
assets/music/catalogue.json (Pixabay has no music API; tracks were picked and
checked for no Content ID registration via browser). Fallback: incompetech
catalog at https://incompetech.com/music/royalty-free/pieces.json (CC BY 4.0).
"""
import hashlib,json,math,subprocess,urllib.request,urllib.parse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE='https://incompetech.com/music/royalty-free/'
LICENSE='https://creativecommons.org/licenses/by/4.0/'
TRACKS={
 'curious':('Sneaky Snitch','Sneaky Snitch.mp3','USUAN1100772'),
 'bright':('Carefree','Carefree.mp3','USUAN1400037'),
 'technology':('Cipher','Cipher2.mp3','USUAN1100844'),
}
def reviewed(mood,root=ROOT):
 p=Path(root)/'assets/music/catalogue.json'
 if not p.exists():return None
 for t in json.loads(p.read_text()).get('tracks',[]):
  if t.get('mood')!=mood:continue
  f=Path(root)/'assets'/t['file']
  if f.exists() and hashlib.sha256(f.read_bytes()).hexdigest()==t['sha256']:
   return t,f.read_bytes()
  # The public repo ships no mp3s: fetch the pinned track at run time, accept it only if the hash matches.
  try:
   url=t.get('cdn_url','')
   if urllib.parse.urlparse(url).hostname!='cdn.pixabay.com':continue
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'KhabarBrain/1.0'}),timeout=30) as r:
    if urllib.parse.urlparse(r.url).hostname!='cdn.pixabay.com':continue
    raw=r.read(12_000_001)
   if len(raw)<=12_000_000 and hashlib.sha256(raw).hexdigest()==t['sha256']:return t,raw
  except Exception:
   continue
 return None
def select(topic):
 tokens=set(topic.lower().split())
 return 'technology' if tokens & {'computer','computers','software','technology','internet','password'} else 'bright' if tokens & {'nature','plants','forest','sunlight'} else 'curious'
def get(url,cap):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'KhabarBrain/1.0'}),timeout=30) as r:
  if urllib.parse.urlparse(r.url).hostname!='incompetech.com':raise ValueError('Music redirect outside source refused')
  raw=r.read(cap+1)
 if len(raw)>cap:raise ValueError('Music download cap exceeded')
 return raw
def prepare(topic,out,fetch=get,root=ROOT):
 out=Path(out);out.mkdir(parents=True,exist_ok=True)
 mood=select(topic)
 entry=reviewed(mood,root)
 if entry is not None:
  t,raw=entry
  path=out/'bed.mp3';path.write_bytes(raw)
  manifest=dict(title=t['title'],creator=t['contributor'],mood=mood,provider='pixabay',source_url=t['page_url'],download_url=t['cdn_url'],license_url=t.get('license_url','https://pixabay.com/service/license-summary/'),license_evidence=t['page_url'],sha256=hashlib.sha256(raw).hexdigest(),cost=0,credit=t['credit'],path=str(path))
  (out/'music-manifest.json').write_text(json.dumps(manifest,indent=2));return manifest
 title,filename,isrc=TRACKS[mood]
 # Refresh catalog membership before any download. A title match alone is not enough.
 catalog=json.loads(fetch(BASE+'pieces.json',5_000_000))
 if not any(e.get('title')==title and e.get('filename')==filename and e.get('isrc')==isrc for e in catalog):raise ValueError('Music identity no longer matches source catalog')
 url=BASE+'mp3-royaltyfree/'+urllib.parse.quote(filename,safe='')
 raw=fetch(url,12_000_000);path=out/'bed.mp3';path.write_bytes(raw)
 credit=f'{title} by Kevin MacLeod (incompetech.com). Licensed under Creative Commons: By Attribution 4.0. {LICENSE} Source: {BASE}music.html . Edited: excerpt/loop, gain, fades and narration ducking.'
 manifest=dict(title=title,creator='Kevin MacLeod',isrc=isrc,mood=mood,provider='incompetech',source_url=BASE+'pieces.json',download_url=url,license_url=LICENSE,license_evidence=BASE+'licenses/',sha256=hashlib.sha256(raw).hexdigest(),cost=0,credit=credit,path=str(path))
 (out/'music-manifest.json').write_text(json.dumps(manifest,indent=2));return manifest

def duration(path):
 return float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(path)]))
def mix(voice,bed,out,seconds=None):
 seconds=duration(voice) if seconds is None else float(seconds)
 if not math.isfinite(seconds) or seconds<=0:raise ValueError('Invalid voice duration')
 # Voice is the sidechain, music is low before ducking. Limit final encode separately.
 fade=max(0,seconds-1.5)
 f=f'[0:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,asplit=2[v][key];[1:a]aresample=48000,loudnorm=I=-32:TP=-9:LRA=7,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,atrim=0:{seconds},afade=t=in:d=0.6,afade=t=out:st={fade}:d=1.5[m];[m][key]sidechaincompress=threshold=0.015:ratio=8:attack=15:release=300[duck];[v][duck]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-18:TP=-2:LRA=11,alimiter=limit=0.70:level=false[a]'
 subprocess.run(['ffmpeg','-v','error','-y','-i',str(voice),'-stream_loop','-1','-i',str(bed),'-filter_complex',f,'-map','[a]','-t',str(seconds),'-ar','48000',str(out)],check=True)
 return seconds
if __name__=='__main__':
 import sys
 p=Path(sys.argv[1]);topic=json.loads((p/'research.json').read_text())['topic'];m=prepare(topic,p/'music');mix(p/'voice.wav',m['path'],p/'voice-with-music.wav')
 for name in ['caption.txt','asset-credits.txt']:
  f=p/name;old=f.read_text() if f.exists() else '';f.write_text(old+'\n\nMusic: '+m['credit']+'\n')
 print('Free music mixed; credits written. Final encoded QC still required.')
