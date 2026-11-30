#!/usr/bin/env python3
"""Saved ice audio + actual Venus HTML shell. CPU only. Static portrait disclosed."""
import sys,json,math,subprocess,io
from pathlib import Path
from urllib.parse import quote
from PIL import Image,ImageDraw,ImageFont,ImageChops,ImageStat
from playwright.sync_api import sync_playwright
from visual_events import draw_phrase_event
from reel_style import tint_icon
ROOT=Path(__file__).resolve().parent.parent
D=Path(sys.argv[1]);OUT=Path(sys.argv[2]);D.mkdir(exist_ok=True,parents=True)
words=json.loads((D/'words_aligned.json').read_text());dur=22.426958
cards=[
 dict(title='Why ice [[floats]]',rows=[dict(icon='drop',left='Ice',right='less dense'),dict(icon='drop',left='Liquid water',right='more dense')]),
 dict(title='Freezing opens the [[arrangement]]',rows=[dict(icon='drop',left='Water molecules',right='spread apart'),dict(icon='check-circle',left='More open',right='solid structure')]),
 dict(title='Ice: [[less dense]]',rows=[dict(icon='drop',left='Less dense',right='than liquid water')]),
 dict(title='A wintry [[water scene]]',rows=[dict(icon='drop',left='Setting only',right='not proof of density')]),
 dict(title='Less dense. Ice [[floats]].',rows=[dict(icon='check-circle',left='The idea',right='lower density')]),
 dict(title='What if ice [[sank]]?',rows=[dict(icon='drop',left='Picture your drink',right='with ice below')])]
tops=[]
with sync_playwright() as p:
 b=p.chromium.launch(headless=True);page=b.new_page(viewport=dict(width=1080,height=960))
 for spec in cards:
  spec.update(template='beats',seconds=30,kicker='Science fact',tag_icon='drop')
  page.goto((ROOT/'assets/demo/cards.html').as_uri()+'#'+quote(json.dumps(spec)));page.reload();page.add_style_tag(content='.title{right:auto!important;width:710px!important;font-size:72px!important}.q{right:auto!important;width:710px!important;font-size:48px!important}');page.evaluate('document.fonts.ready');page.evaluate('document.getAnimations().forEach(a=>{a.pause();a.currentTime=4000})')
  tops.append(Image.open(io.BytesIO(page.screenshot())).convert('RGB').resize((540,480),Image.Resampling.LANCZOS))
 spec=dict(quote='Ice is less dense than liquid water.',org='USGS + NOAA',host='usgs.gov / noaa.gov',highlight=['less dense'])
 page.goto((ROOT/'assets/demo/source.html').as_uri()+'#'+quote(json.dumps(spec)));page.reload();page.add_style_tag(content='.title{right:auto!important;width:710px!important;font-size:72px!important}.q{right:auto!important;width:710px!important;font-size:48px!important}');page.evaluate('document.fonts.ready');page.evaluate('document.getAnimations().forEach(a=>{a.pause();a.currentTime=4000})')
 source=Image.open(io.BytesIO(page.screenshot())).convert('RGB').resize((540,480),Image.Resampling.LANCZOS)
 b.close()
anim={}
for name in ['droplet','thermometer','checkCircle']:
 folder=D/('yellow-'+name)
 subprocess.run([sys.executable,str(ROOT/'scripts/render_lottie_frames.py'),str(ROOT/f'assets/animated/useanimations/{name}.json'),str(folder)],check=True)
 frames=[Image.open(x).convert('RGBA') for x in sorted(folder.glob('*.png'))]
 moving=[i for i in range(1,len(frames)) if sum(ImageStat.Stat(ImageChops.difference(frames[i],frames[i-1])).mean)>.1]
 last=max(moving) if moving else len(frames)-1;seq=frames[1:last+1];anim[name]=seq+seq[-2:0:-1]
photo=Image.open(ROOT/'assets/face/photo.jpg').convert('RGB')
# Same source portrait as the approved reel; do not borrow unrelated mouth movements.
w,h=photo.size;side=min(w,h);photo=photo.crop(((w-side)//2,(h-side)//2,(w+side)//2,(h+side)//2)).resize((540,540),Image.Resampling.LANCZOS).crop((0,20,540,500))
def font(n):return ImageFont.truetype(str(ROOT/'public/fonts/Mukta-ExtraBold.ttf'),n)
cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','540x960','-r','30','-i','-','-i',str(D/'base.mp4'),'-map','0:v','-map','1:a','-vf','scale=1080:1920:flags=lanczos','-c:v','libx264','-preset','veryfast','-crf','18','-c:a','copy','-shortest','-movflags','+faststart',str(OUT)]
p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
starts=[min(w['start'] for w in words if w['line']==n) for n in range(1,7)]
for f in range(math.ceil(dur*30)):
 t=f/30;n=max(i for i,s in enumerate(starts) if s<=t)
 im=Image.new('RGB',(540,960));im.paste(source if t>=dur-2.6 else tops[n],(0,0));im.paste(photo,(0,480));d=ImageDraw.Draw(im)
 d.rounded_rectangle((405,20,530,145),radius=22,fill='#080501',outline='#735200',width=1)
 key='thermometer' if n==1 else 'checkCircle' if n>=4 else 'droplet';a=anim[key][f%len(anim[key])];pulse=1+.06*max(0,1-(t%1.8)/.6);sz=int(87*pulse);a=a.resize((sz,sz),Image.Resampling.LANCZOS);im.paste(a,(467-sz//2,78-sz//2),a)
 d.text((467,130),'SOURCE' if t>=dur-2.6 else 'ICE / WATER',font=font(11),fill='#FFDC00',anchor='mm')
 if t<dur-2.6:draw_phrase_event(im,words,t,font,y=360)
 d.text((270,940),'STATIC PORTRAIT / NARRATION',font=font(14),fill='white',stroke_width=2,stroke_fill='black',anchor='mm')
 wi=next((i for i,w in enumerate(words) if w['start']<=t<w['end']),None)
 if wi is not None:
  group=[w for w in words if w['line']==words[wi]['line']];idx=group.index(words[wi]);group=group[idx//5*5:idx//5*5+5];size=28
  while sum(d.textlength(w['w']+' ',font=font(size)) for w in group)>520:size-=1
  widths=[d.textlength(w['w']+' ',font=font(size)) for w in group];x=(540-sum(widths))/2
  for w,ww in zip(group,widths):d.text((x,471),w['w'],font=font(size),fill='#FF3043' if w is words[wi] else 'white',stroke_width=3,stroke_fill='black');x+=ww
 p.stdin.write(im.tobytes())
p.stdin.close()
if p.wait():raise SystemExit('render failed')
print(OUT)
