#!/usr/bin/env python3
"""Public local vector JSON -> transparent PNG frames on CPU, no network calls.
Usage render_lottie_frames.py INPUT.json OUTPUT_DIR [--light]
Reject external assets; no expressions/remote references are fetched.
"""
import json,sys
from pathlib import Path
from rlottie_python import LottieAnimation
from reel_style import STYLE, tint_icon
src=Path(sys.argv[1]);out=Path(sys.argv[2]);d=json.loads(src.read_text())
if any(a.get('p') or a.get('u') for a in d.get('assets',[])):raise ValueError('External/image assets not supported')
def recolor(x):
 if isinstance(x,dict):
  if x.get('ty') in ('st','fl') and isinstance(x.get('c',{}).get('k'),list) and not x['c'].get('a'):
   x['c']['k']=[1,220/255,0,1]
  for v in x.values():recolor(v)
 elif isinstance(x,list):
  for v in x:recolor(v)
# House yellow is the default; --light is retained as a compatible alias.
recolor(d)
a=LottieAnimation.from_data(json.dumps(d));out.mkdir(parents=True,exist_ok=True)
fps=float(d.get('fr',30));n=min(90,round((d['op']-d['ip'])/fps*30))
for i in range(n):
 f=min(int(d['op'])-1,int(d['ip']+i*fps/30));tint_icon(a.render_pillow_frame(frame_num=f,width=180,height=180)).save(out/f'{i:03d}.png')
(out/'frames.json').write_text(json.dumps(dict(count=n,fps=30,source=str(src),recolored=True,style=STYLE['id'],icon_color=STYLE['icon'])))
print('Rendered frames',n)
