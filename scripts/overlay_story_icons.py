#!/usr/bin/env python3
"""Replace only a fixed icon patch in an existing reel. Audio stream copied.
CPU preview: reviewed beat ranges explicit, no claims/content rewritten.
"""
import sys,json,math,io,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageFilter
import cairosvg
from reel_style import STYLE, tint_icon
ROOT=Path(__file__).resolve().parent.parent
src,out=sys.argv[1:3];cache=Path('/tmp/story-icon-patch');cache.mkdir(exist_ok=True)
dur=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',src]))
beats=[(0,4.25,'clock'),(4.25,8.9,'orbit'),(8.9,14.6,'clock'),(14.6,19.55,'reverse'),(19.55,23.4,'heat'),(23.4,dur,'source')]
frames={}
for key,d in [('clock','/tmp/animated-clock'),('orbit','/tmp/anim-sun'),('reverse','/tmp/anim-rotateCcw'),('heat','/tmp/anim-alertTriangle'),('source','/tmp/anim-checkCircle')]:
 native=[Image.open(p).convert('RGBA') for p in sorted(Path(d).glob('*.png'))]
 # Strip native static tail, then ping-pong only changing frames. No freeze/reset gap.
 from PIL import ImageChops,ImageStat
 moving=[i for i in range(1,len(native)) if sum(ImageStat.Stat(ImageChops.difference(native[i],native[i-1])).mean)>.1]
 last=max(moving) if moving else len(native)-1
 first=1
 seq=native[first:last+1]
 frames[key]=seq+seq[-2:0:-1]
# 250x250 existing top-right badge only, no face/logo/text edits.
p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgba','-s','250x250','-r','30','-i','-','-c:v','qtrle',str(cache/'patch.mov')],stdin=subprocess.PIPE)
for f in range(math.ceil(dur*30)):
 t=f/30;a,b,key=next(x for x in beats if x[0]<=t<x[1]);local=t-a;z=min(1,local/.33);q=z-1;sc=1+2.70158*q*q*q+1.70158*q*q
 bg=(255,255,255,255) if key=='source' else (8,3,0,255)
 im=Image.new('RGBA',(250,250),bg);d=ImageDraw.Draw(im)
 d.rounded_rectangle((5,5,245,245),radius=45,fill=(8,5,1,255),outline=(115,82,0,255),width=2)
 image=frames[key][int(local*30)%len(frames[key])].copy()
 # One consistent yellow/red palette for every downloaded Lottie, native paths animate.
 image=tint_icon(image)
 # A new accent event every 1.8 s throughout the unchanged narration.
 cadence=1.8;phase=(t%cadence)/cadence
 pulse=max(0,1-phase*3)
 n=max(1,min(210,round(176*sc*(1+.10*pulse))));image=image.resize((n,n),Image.Resampling.LANCZOS);im.alpha_composite(image,(125-n//2,116-n//2))
 d=ImageDraw.Draw(im)
 if phase<.55:
  d.arc((13,13,237,237),-90,-90+min(1,phase/.45)*360,fill=(255,48,67,255),width=5)
 label={'clock':'SPIN / DAY','orbit':'YEAR / ORBIT','reverse':'BACKWARDS','heat':'HOTTEST','source':'SOURCE'}[key]
 from PIL import ImageFont
 ft=ImageFont.truetype(str(ROOT/'public/fonts/Mukta-ExtraBold.ttf'),22)
 d.text((125,228),label,font=ft,fill=(255,220,0,255),anchor='mm')
 p.stdin.write(im.tobytes())
p.stdin.close()
if p.wait():raise SystemExit('patch rendering failed')
subprocess.run(['ffmpeg','-v','error','-y','-i',src,'-i',str(cache/'patch.mov'),'-filter_complex','[0:v][1:v]overlay=810:40:shortest=1[v]','-map','[v]','-map','0:a','-c:v','libx264','-preset','veryfast','-crf','16','-c:a','copy','-movflags','+faststart',out],check=True)
Path(out+'.beats.json').write_text(json.dumps(beats,indent=2));print('Overlay complete; original audio copied, icon patch x810 y40 250x250')
