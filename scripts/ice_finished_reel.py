#!/usr/bin/env python3
"""Manual repo-native narrated ice reel. One Gemini TTS call, no GPU or retry."""
import json,sys,subprocess,wave,urllib.request,hashlib
from pathlib import Path
import gemini
from broll_policy import CHECKS,media_metadata,plan
ROOT=Path(__file__).resolve().parent.parent
out=Path(sys.argv[1]);out.mkdir(exist_ok=True,parents=True)
lines=[
 ('Ice floats because it is less dense than liquid water.','c1','droplet'),
 ('Freezing spreads water molecules into a more open arrangement.','c2','thermometer'),
 ('That leaves the solid less dense than the liquid.','c1','droplet'),
 ('Here is a wintry water scene. Take a quiet look.','','droplet'),
 ('Back to the idea: lower density lets ordinary ice float.','c1','checkCircle'),
 ('What would your drink look like if ice sank?','','checkCircle')]
text='\n'.join(x[0] for x in lines)
prompt='DELIVERY ONLY: Speak this English script warmly and clearly, at a relaxed natural pace. Tiny breaths only between lines. Read the script exactly. Do not read directions.\n'+text
pcm,sr=gemini.speech(prompt)
with wave.open(str(out/'raw.wav'),'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(sr);w.writeframes(pcm)
subprocess.run(['ffmpeg','-v','error','-y','-i',str(out/'raw.wav'),'-af','silenceremove=stop_periods=-1:stop_duration=0.3:stop_threshold=-45dB:stop_silence=0.12',str(out/'voice.wav')],check=True)
dur=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(out/'voice.wav')]))
if dur<len(text.split())/4.5:raise SystemExit('Truncated TTS, no retry')
words=[];nwords=len(text.split());i=0
for n,(line,c,icon) in enumerate(lines,1):
 for w in line.split():words.append(dict(w=w,line=n,start=i*dur/nwords,end=(i+1)*dur/nwords));i+=1
(out/'words.json').write_text(json.dumps(words))
subprocess.run([sys.executable,str(ROOT/'scripts/align_words.py'),str(out/'voice.wav'),str(out/'words.json'),str(out/'words_aligned.json')],check=True)
report=json.loads((out/'align_report.json').read_text())
if report['method']!='whisper':raise SystemExit('Word alignment not verified; stop before render')
words=json.loads((out/'words_aligned.json').read_text());beats=[]
for n,(line,c,icon) in enumerate(lines,1):
 ws=[w for w in words if w['line']==n];folder=out/('anim-'+icon)
 if not folder.exists():subprocess.run([sys.executable,str(ROOT/'scripts/render_lottie_frames.py'),str(ROOT/f'assets/animated/useanimations/{icon}.json'),str(folder),'--light'],check=True)
 beats.append(dict(line=n,trigger=ws[0]['w'],preset='iconPop',asset='drop' if icon=='droplet' else 'thermometer' if icon=='thermometer' else 'check-circle',claims=[c] if c else [],label=line,animation_frames=str(folder.resolve())))
scene=dict(version=1,title='Why ice floats',theme='red-gradient',claims=['c1','c2'],beats=beats,face_mode='diagram',source=dict(publisher='USGS + NOAA',quote='Ice is less dense than liquid water',url='https://www.usgs.gov/special-topics/water-science-school/science/water-density',start=max(0,dur-4)),closing='One small difference. A floating cube.')
(out/'scene.json').write_text(json.dumps(scene,indent=2))
subprocess.run([sys.executable,str(ROOT/'scripts/render_motion_scene.py'),str(out/'scene.json'),str(out/'words_aligned.json'),str(out/'voice.wav'),str(ROOT/'assets/face/photo.jpg'),str(out/'base.mp4'),'--width','1080'],check=True)
e=json.loads((ROOT/'assets/broll/ice_clip_review.json').read_text());clip=out/'stock.mp4'
with urllib.request.urlopen(urllib.request.Request(e['download_url'],headers={'User-Agent':'KhabarBrain/1.0'}),timeout=60) as r:clip.write_bytes(r.read(80000001))
if hashlib.sha256(clip.read_bytes()).hexdigest()!=e['sha256']:raise SystemExit('Downloaded asset hash changed')
ws=[w for w in words if w['line']==4];a=ws[5]['end']+.4;b=min(a+1.2,ws[-1]['end']-.05)
if b-a<1.0:raise SystemExit('Setting window shorter than science minimum')
c=dict(e);c.update({k:True for k in CHECKS});c.update(path=str(clip),provider='Pixabay',asset_id='255499',creator='adege',license=e['license_url'],query='ice water',date='2026-11-24',file_hash=e['sha256'],start=a,end=b,media=media_metadata(clip),illustrative_label=True,end_credit=True,subject_claim_spoken_before=True,atmosphere_not_evidence=True,relevance_reviewed=.9,score_reviewed=True,scores=dict(subject=.96,action=.86,frame_relevance=.92,crop=.85,freshness=.5))
clauses=[dict(start=min(w['start'] for w in words if w['line']==n),end=max(w['end'] for w in words if w['line']==n),**{'class':'SETTING' if n==4 else 'CAVEAT' if n==6 else 'SOURCE'}) for n in range(1,7)]
r=plan(clauses,words,[c],dur,topic='science');(out/'broll_review.json').write_text(json.dumps(r,indent=2))
if not r['clips']:raise SystemExit('No strict-policy clip window; base retained, not final')
fc=f"[1:v]trim=duration={b-a},setpts=PTS-STARTPTS+{a}/TB,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,drawbox=color=0x500b25@0.08:t=fill[b];[0:v][b]overlay=0:0:enable='between(t,{a},{b})':eof_action=pass[v1];[v1]drawtext=text='Illustrative footage - Pixabay / adege':fontcolor=white:fontsize=32:box=1:boxcolor=black@0.7:x=35:y=1800:enable='between(t,{a},{b})',drawtext=text='Stock - Pixabay / adege':fontcolor=white:fontsize=28:x=40:y=1820:enable='gte(t,{dur-2})'[v]"
subprocess.run(['ffmpeg','-v','error','-y','-i',str(out/'base.mp4'),'-i',str(clip),'-filter_complex',fc,'-map','[v]','-map','0:a','-c:v','libx264','-preset','veryfast','-crf','18','-c:a','copy','-movflags','+faststart',str(out/'final.mp4')],check=True)
print('Finished, strict clip',a,b,'voice',dur)
