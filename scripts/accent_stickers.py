"""Supplementary illustrative concept stickers from the existing MIT pack.
Not anatomy or chemistry evidence. Never replaces text/stock or alters narration.
"""
import json,re,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RULES=[(r'\b(water|tear|tears|cry|crying)\b','ua-droplet'),(r'\b(protective|protection)\b','ua-shield'),(r'\b(gas|drifts)\b','ua-wind'),(r'\b(convert|rearrange|into)\b','ua-refresh'),(r'\b(releases|release)\b','ua-arrow-right'),(r'\b(eyes|vision)\b','ua-visibility'),(r'\b(earth|planet|world)\b','ua-globe'),(r'\b(star|stars)\b','ua-star'),(r'\b(sun|sunlight|solar)\b','ua-sun'),(r'\b(ice|frozen|freezing|snow)\b','ua-cloud-snow'),(r'\b(lightning|storm|thunder)\b','ua-cloud-lightning'),(r'\b(heart|hearts)\b','ua-heart'),(r'\b(minutes|seconds|time)\b','ua-clock'),(r'\b(moon)\b','ua-moon'),(r'\b(energy|electricity)\b','ua-zap'),(r'\b(temperature|hotter|heat|cold)\b','ua-thermometer')]
def apply(t,root=ROOT):
 entries={a['id']:a for a in json.loads((root/'assets/animated/useanimations-all/manifest.json').read_text())['assets']};report=[]
 t.setdefault('icons',{})
 for s in t['scenes']:
  if s.get('typography'):continue
  text=s.get('narration',s.get('title','')).lower();selected=[]
  for pattern,key in RULES:
   if re.search(pattern,text) and key not in selected:selected.append(key)
  selected=selected[:2]
  for key in selected:
   e=entries[key];raw=(root/e['path']).read_bytes()
   if hashlib.sha256(raw).hexdigest()!=e['sha256']:raise ValueError('Sticker hash mismatch')
   data=json.loads(raw)
   def tint(x):
    if isinstance(x,dict):
     if x.get('ty') in ('st','fl') and not x.get('c',{}).get('a') and isinstance(x.get('c',{}).get('k'),list):
      c=x['c']['k'];x['c']['k']=[1,220/255,0,c[3] if len(c)>3 else 1]
     for v in x.values():tint(v)
    elif isinstance(x,list):
     for v in x:tint(v)
   tint(data);t['icons'][key]=data
  s['accent_icons']=selected
  report.append({'scene':s['id'],'icons':selected,'scope':'illustrative concept accents, not factual diagrams'})
 t['accent_icon_selection']=report;return t
if __name__=='__main__':
 p=Path(sys.argv[1]);t=apply(json.loads(p.read_text()));p.write_text(json.dumps(t,indent=2));print('Added concept sticker accents to',sum(bool(s.get('accent_icons')) for s in t['scenes']),'scenes')
