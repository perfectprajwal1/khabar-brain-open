"""Local manual preview compositor, not production broll-policy approval.
Consumes a rendered 29.2s top and prior approved 26s split preview. Exact reviewed
storm-context insert only. No network, voice generation, stock ranking or posting.
"""
import argparse,json,hashlib,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--top',type=Path,required=True);p.add_argument('--previous',type=Path,required=True);p.add_argument('--candidates',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
r=json.loads((a.candidates/'review.json').read_text());asset=next(x for x in r['clips'] if x['id']=='pixabay-283426');media=a.candidates/'downloads/283426.mp4'
if hashlib.sha256(media.read_bytes()).hexdigest()!=asset['sha256']:raise SystemExit('Stock hash mismatch')
credit=a.out.parent/'stock-credit.txt';credit.write_text('STORM CONTEXT / NOT EVENT EVIDENCE\n'+asset['credit'])
# 4.8-6s is an explicitly reviewed atmosphere insert after the storm introduction.
# This manual preview placement is not a production policy pass (abstract aside).
f="[1:v]trim=duration=1.2,setpts=PTS-STARTPTS+4.8/TB,crop=1620:1440:470:0,scale=1080:960,drawbox=x=0:y=865:w=iw:h=95:color=black@0.7:t=fill,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:textfile="+str(credit)+":fontcolor=white:fontsize=23:x=48:y=882[stock];[0:v][stock]overlay=0:0:enable='between(t,4.8,6.0)':eof_action=pass[top];[2:v]crop=1080:960:0:960,tpad=stop_mode=clone:stop_duration=3.2,drawbox=x=0:y=0:w=iw:h=70:color=black:t=fill:enable='gte(t,26.011)'[bottom];[top][bottom]vstack=inputs=2[v];[2:a]apad=pad_dur=3.2[a]"
subprocess.run(['ffmpeg','-y','-i',str(a.top),'-i',str(media),'-i',str(a.previous),'-filter_complex',f,'-map','[v]','-map','[a]','-t','29.211','-c:v','libx264','-preset','ultrafast','-crf','22','-c:a','aac','-b:a','192k',str(a.out)],check=True)
