#!/usr/bin/env python3
"""Generic CPU renderer for a validated phrase manifest. SVG/Pillow/FFmpeg only.
Usage: render_motion_scene.py SCENE.json WORDS.json VOICE FACE OUTPUT.mp4 [--width 540]
All content lives in the scene. Static face is a disclosed proof mode, not lip sync.
"""
import sys,json,math,subprocess,io,functools
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageFilter
import cairosvg
from motion_scene import validate
from visual_events import draw_phrase_event
from reel_style import STYLE, tint_icon
ROOT=Path(__file__).resolve().parent.parent
scene_path,word_path,voice,face,out=sys.argv[1:6]
W=int(sys.argv[sys.argv.index('--width')+1]) if '--width' in sys.argv else 540
if W not in (540,1080):raise ValueError('width 540 or 1080 only')
# Render in logical pixels and upscale for 1080. Explicitly not extra image detail.
S=540;H=960;scene=json.loads(Path(scene_path).read_text());words=json.loads(Path(word_path).read_text())
dur=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',voice]))
beats=validate(scene,words,dur);Path(out+'.manifest.json').write_text(json.dumps(dict(scene=scene,resolved=beats),indent=2))
fp=str(ROOT/'public/fonts/Mukta-ExtraBold.ttf')
@functools.lru_cache(None)
def font(n):return ImageFont.truetype(fp,n)
def ease(t):return 1-(1-min(1,max(0,t)))**3
def wrap(s,limit,size):
 d=ImageDraw.Draw(Image.new('RGB',(1,1)));lines=[];line=''
 for w in s.split():
  v=(line+' '+w).strip()
  if d.textlength(v,font=font(size))>limit and line:lines.append(line);line=w
  else:line=v
 if line:lines.append(line)
 return lines
@functools.lru_cache(None)
def icon(name):
 p=ROOT/f'assets/icons/phosphor-duotone/{name}.svg'
 if not p.exists():p=ROOT/f'assets/icons/phosphor/{name}.svg'
 svg=p.read_text().replace('currentColor',STYLE['icon']).replace('opacity="0.2"','opacity="0.42"')
 return Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode(),output_width=180,output_height=180))).convert('RGBA')
# Prepared gradient chip is reused, no per-frame expensive blur.
chip=Image.new('RGBA',(180,180));px=chip.load()
for y in range(180):
 for x in range(180):
  z=(x+y)/358;px[x,y]=(8,5,1,255)
mask=Image.new('L',(180,180));ImageDraw.Draw(mask).rounded_rectangle((0,0,179,179),radius=38,fill=255);chip.putalpha(mask)
photo=Image.open(face).convert('RGB').resize((480,480));title=wrap(scene['title'],470,29)
cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{S}x{H}','-r','30','-i','-','-i',voice]
if W!=540:cmd+=['-vf','scale=1080:1920:flags=lanczos']
cmd+=['-c:v','libx264','-preset','veryfast','-crf','19','-c:a','aac','-map','0:v','-map','1:a','-shortest','-movflags','+faststart',out]
p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
for f in range(math.ceil(dur*30)):
 t=f/30;im=Image.new('RGB',(S,H),'#100407')
 # Cached atmosphere layer drifts slowly, no visible strobe or busy confetti.
 if f==0:
  atmosphere=Image.new('RGB',(640,1060));ap=atmosphere.load()
  for ay in range(1060):
   for ax in range(640):
    glow=math.exp(-(((ax-320)/300)**2+((ay-255)/280)**2))
    ap[ax,ay]=(int(11+63*glow),int(6+7*glow),int(6+12*glow))
 dx=int(30+25*math.sin(t*.16));dy=int(30+20*math.cos(t*.13));im=atmosphere.crop((dx,dy,dx+540,dy+960));d=ImageDraw.Draw(im)
 for j in range(15):
  x=(j*83+int(7*math.sin(t+j)))%540;y=(j*137+int(t*6))%510;d.ellipse((x,y,x+2,y+2),fill='#641126')
 d.rounded_rectangle((22,18,518,35+len(title)*34),radius=12,fill='#c90e30')
 for j,line in enumerate(title):d.text((270,42+j*34),line,font=font(29),fill='white',anchor='mm')
 if scene.get('face_mode')=='diagram':
  d.rounded_rectangle((30,510,510,930),radius=22,fill='#1a1421',outline='#7b2641',width=2)
  d.rectangle((45,715,495,910),fill='#123e56')
  yy=685+int(3*math.sin(t*1.4));d.rounded_rectangle((215,yy,325,yy+85),radius=12,fill='#a2deed',outline='#e4f7ff',width=3)
  d.text((270,565),'ICE / LIQUID WATER',font=font(27),fill='white',anchor='mm')
  d.text((270,860),'Illustrative diagram, not to scale',font=font(20),fill='#c0dce5',anchor='mm')
 else:
  zoom=1+.025*t/dur;ps=int(480*zoom);ph=photo.resize((ps,ps),Image.Resampling.LANCZOS);off=(ps-480)//2;ph=ph.crop((off,off,off+480,off+480))
  im.paste(ph,(30,480));d=ImageDraw.Draw(im);d.rounded_rectangle((29,479,510,959),radius=8,outline='#a81b3e',width=2)
  d.text((270,930),'STATIC FACE / CPU STYLE PREVIEW',font=font(16),fill='white',anchor='mm')
 active=[b for b in beats if b['startFrame']<=f]
 b=active[-1] if active else None
 end_at=float(scene['source'].get('start',max(0,dur-4)))
 if t<end_at and b:
  z=min(1,max(0,(f-b['startFrame'])/10));q=z-1;sc=1+4.8*q*q*q+3.8*q*q
  n=max(1,min(200,round(158*sc)));cy=195
  if 0<f-b['startFrame']<10:
   d.ellipse((270-n*.57,cy-n*.57,270+n*.57,cy+n*.57),fill='#650c22',outline='#ff3459',width=4)
  halo=Image.new('RGBA',(540,960));hd=ImageDraw.Draw(halo);hd.ellipse((270-n*.63,cy-n*.63,270+n*.63,cy+n*.63),fill=(255,24,78,95));halo=halo.filter(ImageFilter.GaussianBlur(22));im=Image.alpha_composite(im.convert('RGBA'),halo).convert('RGB')
  ch=chip.resize((n,n),Image.Resampling.LANCZOS);im.paste(ch,(270-n//2,cy-n//2),ch)
  a=icon(b['asset'])
  if b.get('animation_frames'):
   ad=Path(b['animation_frames']);meta=json.loads((ad/'frames.json').read_text());ix=(f-b['startFrame'])%meta['count'];a=Image.open(ad/f'{ix:03d}.png').convert('RGBA')
  a=tint_icon(a).resize((max(1,int(n*.82)),)*2,Image.Resampling.LANCZOS);im.paste(a,(270-a.width//2,cy-a.height//2),a)
  d=ImageDraw.Draw(im);label=wrap(b.get('label',''),450,32)
  if len(label)>4:raise ValueError('label wraps beyond safe zone')
  for j,line in enumerate(label):
   dx=int(50*(1-ease((f-b['startFrame']-j*4)/15))) if b['preset']=='cardSlide' else 0
   yy=314+j*43
   d.rounded_rectangle((28+dx,yy+2,518+dx,yy+41),radius=12,fill='#080205')
   # Two-tone edge and inset make the panel read as a lit surface.
   d.rounded_rectangle((25+dx,yy-4,515+dx,yy+36),radius=12,fill='#581027',outline='#b93658',width=1)
   d.line((40+dx,yy-3,500+dx,yy-3),fill='#ed718d',width=1)
   d.text((270+dx,yy+15),line,font=font(32),fill='#fff0cf',anchor='mm')
   if b['preset']=='strikeThrough' and j==0:
    prog=ease((f-b['startFrame'])/12);d.text((270,420),b['rejection'],font=font(23),fill='#bfa5ad',anchor='mm');d.line((110,420,110+320*prog,420),fill='#ff294b',width=4)
  if b['preset']=='stampSlam':
   stamp_scale=1+.45*(1-ease((f-b['startFrame'])/12));sw=int(290*stamp_scale);sh=int(31*stamp_scale);d.rectangle((270-sw//2,427-sh//2,270+sw//2,427+sh//2),outline='#ff294b',width=3);d.text((270,427),'SOURCE-BACKED',font=font(int(20*stamp_scale)),fill='#ff526a',anchor='mm')
 elif t>=end_at:
  a=icon('seal-check').resize((72,72));im.paste(a,(438,112),a);d=ImageDraw.Draw(im)
  d.text((28,120),'SOURCE CHECK',font=font(22),fill='#ff4d6c')
  quote=wrap(scene['source']['quote'],455,29)
  if len(quote)>5:raise ValueError('source quote too long')
  for j,line in enumerate(quote):d.text((28,173+j*37),line,font=font(29),fill='#fff0e6')
  d.text((28,390),scene['source']['publisher'],font=font(22),fill='#ff8196')
  for j,line in enumerate(wrap(scene.get('closing',''),470,25)[:2]):d.text((270,445+j*28),line,font=font(25),fill='white',anchor='mm')
 if t<end_at:draw_phrase_event(im,words,t,font,y=415)
 wi=next((i for i,w in enumerate(words) if w['start']<=t<w['end']),None)
 if wi is not None:
  group=[w for w in words if w['line']==words[wi]['line']];idx=group.index(words[wi]);group=group[(idx//5)*5:(idx//5)*5+5]
  size=28
  while sum(d.textlength(w['w']+' ',font=font(size)) for w in group)>510 and size>18:size-=1
  widths=[d.textlength(w['w']+' ',font=font(size)) for w in group];x=(540-sum(widths))/2;d.rectangle((0,459,540,500),fill='#100407')
  for w,ww in zip(group,widths):d.text((x,465),w['w'],font=font(size),fill='#ff3758' if w is words[wi] else 'white');x+=ww
 p.stdin.write(im.convert('RGB').tobytes())
p.stdin.close()
if p.wait():raise SystemExit('ffmpeg failed')
print('Rendered',out,'beats',len(beats),'duration',dur,'resolution',W)
