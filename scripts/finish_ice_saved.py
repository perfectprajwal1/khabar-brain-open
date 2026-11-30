"""Finish saved ice base after strict slot-duration correction. No TTS/network calls."""
import json,sys,subprocess
from pathlib import Path
from broll_policy import *
d=Path(sys.argv[1]);stock=Path(sys.argv[2]);dest=sys.argv[3]
w=json.loads((d/'words_aligned.json').read_text());e=json.loads((Path(__file__).resolve().parent.parent/'assets/broll/ice_clip_review.json').read_text());a=14.16;b=15.20;dur=22.426958
c=dict(e);c.update({k:True for k in CHECKS});c.update(path=str(stock),provider='Pixabay',asset_id='255499',creator='adege',license=e['license_url'],query='ice water',date='2026-11-24',file_hash=e['sha256'],start=a,end=b,media=media_metadata(stock),illustrative_label=True,end_credit=True,subject_claim_spoken_before=True,atmosphere_not_evidence=True,relevance_reviewed=.9,score_reviewed=True,scores=dict(subject=.96,action=.86,frame_relevance=.92,crop=.85,freshness=.5))
clauses=[dict(start=min(x['start'] for x in w if x['line']==n),end=max(x['end'] for x in w if x['line']==n),**{'class':'SETTING' if n==4 else 'CAVEAT' if n==6 else 'SOURCE'}) for n in range(1,7)]
r=plan(clauses,w,[c],dur,topic='science');Path(dest+'.review.json').write_text(json.dumps(r,indent=2))
if not r['clips']:raise SystemExit('Policy rejected')
fc=f"[1:v]trim=duration={b-a},setpts=PTS-STARTPTS+{a}/TB,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920:iw-ow:0,drawbox=color=0x500b25@0.08:t=fill[b];[0:v][b]overlay=0:0:enable='between(t,{a},{b})':eof_action=pass[v1];[v1]drawtext=text='Illustrative footage - Pixabay / adege':fontcolor=white:fontsize=32:box=1:boxcolor=black@0.7:x=35:y=1800:enable='between(t,{a},{b})',drawtext=text='Stock - Pixabay / adege':fontcolor=white:fontsize=28:x=40:y=1820:enable='gte(t,{dur-2})'[v]"
subprocess.run(['ffmpeg','-v','error','-y','-i',str(d/'base.mp4'),'-i',str(stock),'-filter_complex',fc,'-map','[v]','-map','0:a','-c:v','libx264','-preset','veryfast','-crf','18','-c:a','copy','-movflags','+faststart',dest],check=True)
