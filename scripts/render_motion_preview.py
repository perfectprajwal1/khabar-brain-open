#!/usr/bin/env python3
"""CPU-only storyboard preview. Static face, not lip sync. No external calls."""
import sys,json,math,subprocess,io
import cairosvg
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from beat_manifest import resolve
ROOT=Path(__file__).resolve().parent.parent
D=Path(sys.argv[1]);dest=sys.argv[2];W,H=540,960
words=json.loads((D/'words_motion.json').read_text())
beats=resolve(json.loads((ROOT/'assets/motion/venus_beats.json').read_text()),words,{'venus','spin','orbit','reverse','solar','clocks','question'},{'c1','c3','c4'})
Path(dest+'.beats.json').write_text(json.dumps(beats,indent=2))
voice=str(D/'voice.mp3');dur=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',voice]))
photo=Image.open(ROOT/'assets/face/photo.jpg').convert('RGB').resize((440,440))
fontp=str(ROOT/'public/fonts/Mukta-ExtraBold.ttf')
def font(n):return ImageFont.truetype(fontp,n)
def text(d,xy,s,size=28,fill='#f5efed',anchor=None):d.text(xy,s,font=font(size),fill=fill,anchor=anchor)
def ease(t):return 1-(1-min(1,max(0,t)))**3
icons={}
for name in ('clock','arrows-counter-clockwise','arrow-u-up-left','sun','moon','check-circle'):
    svg=(ROOT/f'assets/icons/phosphor/{name}.svg').read_text().replace('currentColor','#ffe1a5')
    icons[name]=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode(),output_width=180,output_height=180))).convert('RGBA')
def pop_icon(im,name,x,y,frame,start,size=94):
    z=min(1,max(0,(frame-start)/10))
    # Back easing: visible overshoot then settle, ten frames total.
    q=z-1;sc=1+4.8*q*q*q+3.8*q*q
    n=max(1,round(size*sc))
    if 0<frame-start<10:
        dd=ImageDraw.Draw(im);r=int(n*.66)
        dd.ellipse((x-r,y-r,x+r,y+r),fill='#7d0c25',outline='#ff3658',width=4)
    a=icons[name].resize((n,n),Image.Resampling.LANCZOS)
    im.paste(a,(int(x-n/2),int(y-n/2)),a)

p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','540x960','-r','30','-i','-','-i',voice,'-c:v','libx264','-preset','veryfast','-crf','19','-c:a','aac','-map','0:v','-map','1:a','-shortest','-movflags','+faststart',dest],stdin=subprocess.PIPE)
for f in range(math.ceil(dur*30)):
 t=f/30;im=Image.new('RGB',(W,H),'#100406');d=ImageDraw.Draw(im)
 for j in range(20):
  x=(j*83+int(10*math.sin(t+j)))%540;y=(j*137+int(t*8))%960
  d.ellipse((x,y,x+2,y+2),fill='#48212b')
 # Same photo, unchanged identity. Deliberately static preview, clearly labeled.
 im.paste(photo,(50,515));d=ImageDraw.Draw(im)
 d.rectangle((50,515,489,954),outline='#ff2446',width=3)
 text(d,(270,920),'STATIC FACE | MOTION PREVIEW',18,anchor='mm')
 d.rectangle((0,945,540,960),fill='#100406')
 text(d,(28,20),'VENUS / TWO CLOCKS',23,fill='#ff304d')
 current=[b for b in beats if b['startFrame']<=f]
 b=current[-1] if current else beats[0];progress=ease((f-b['startFrame'])/b['durationFrames']);asset=b['asset']
 if t<17:
  d.rounded_rectangle((27,51,513,106),radius=10,fill='#c8102e')
  text(d,(270,78),'A year before one spin.',34,anchor='mm')
  # Rotating latitude streaks, illustrative not physically scaled.
  radius=int(65*(.45+.55*progress)) if asset=='venus' else 65
  cx,cy=270,188;d.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),fill='#d69b62',outline='#efcf9b',width=2)
  # Simple layered sphere shading, illustrative rather than physically modeled.
  for rr in range(radius-2,0,-1):
   k=rr/max(1,radius);col=(int(218-45*k),int(164-53*k),int(103-42*k))
   d.ellipse((cx-rr-8*(1-k),cy-rr-7*(1-k),cx+rr-8*(1-k),cy+rr-7*(1-k)),fill=col)
  for j in range(5):
   yy=cy-42+j*21;xx=cx+int(37*math.sin(-t*1.3+j*.8));d.arc((xx-35,yy-8,xx+35,yy+8),0,160,fill='#805c46',width=3)
  text(d,(270,268),'illustrative rotation',15,fill='#cbaeb6',anchor='mm')
  rows=[('Spin once','243 Earth days','spin'),('Orbit the Sun','225 Earth days','orbit'),('Sun to Sun','117 Earth days','solar')]
  for j,(label,value,name) in enumerate(rows):
   beat=next(x for x in beats if x['asset']==name);pr=ease((f-beat['startFrame'])/15)
   if f<beat['startFrame']:continue
   y=296+j*55;dx=int((1-pr)*100)
   d.rounded_rectangle((25+dx,y,515+dx,y+48),radius=10,fill='#540b19',outline='#ff2745')
   text(d,(40+dx,y+7),label,25);text(d,(495+dx,y+7),value,27,fill='#ffdca0',anchor='ra')
  if any(x['asset']=='reverse' for x in current):
   text(d,(270,480),'SPINS BACKWARDS',int(20+5*progress),fill='#ff304d',anchor='mm')
 else:
  text(d,(28,85),'SOURCE CHECK',22,fill='#f1a6b4')
  for j,line in enumerate(['243 Earth days long','... which takes only','225 Earth days']):text(d,(28,135+j*46),line,34)
  text(d,(28,345),'NASA / science.nasa.gov',23,fill='#f1c1ca')
  text(d,(28,385),'Solar day: ESA + NHM',20,fill='#cbaeb6')
  text(d,(270,462),'Which clock is your day?',31,anchor='mm')
 # A distinct hero icon on each phrase trigger, not a generic planet stand-in.
 icon_map={'venus':'sun','spin':'clock','orbit':'sun','reverse':'arrow-u-up-left','solar':'sun','clocks':'clock','question':'check-circle'}
 if t>=17:
  pop_icon(im,'clock' if asset=='clocks' else 'check-circle',435,85,f,b['startFrame'],90)
 else:
  pop_icon(im,icon_map[asset],110,182,f,b['startFrame'],96)
  if asset in ('spin','reverse'):
   pop_icon(im,'arrows-counter-clockwise',430,182,f,b['startFrame'],94)
  if asset=='orbit':
   d=ImageDraw.Draw(im);d.ellipse((371,133,489,225),outline='#ff304d',width=3)
   pop_icon(im,'sun',430,179,f,b['startFrame'],62)
  if asset=='solar':
   pop_icon(im,'sun',430,182,f,b['startFrame'],94)
   text(ImageDraw.Draw(im),(430,244),'NEXT SUN',16,fill='#ff304d',anchor='mm')
 # Phrase chunk with active-word red caption. Timings from CPU Whisper, not verified lip sync.
 wi=next((i for i,w in enumerate(words) if w['start']<=t<w['end']),None)
 if wi is not None:
  line=words[wi]['line'];group=[w for w in words if w['line']==line];idx=group.index(words[wi]);group=group[(idx//5)*5:(idx//5)*5+5]
  sizes=[d.textlength(w['w']+' ',font=font(28)) for w in group];x=(W-sum(sizes))/2
  d.rectangle((0,493,540,543),fill='#100406')
  for w,sz in zip(group,sizes):text(d,(x,499),w['w'],28,fill='#ff495d' if w is words[wi] else '#ffffff');x+=sz
 p.stdin.write(im.tobytes())
p.stdin.close()
if p.wait():raise SystemExit('Render failed')
print('Rendered',dest,'frames',math.ceil(dur*30),'timing: whisper')
