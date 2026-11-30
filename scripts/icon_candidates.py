"""Reviewed literal aliases and bounded candidate diversity, not semantic approval."""
import re
ALIASES={
 'heart':['heart','hearts','heartbeat'],'heart-v2':['heart','hearts','heartbeat'],
 'activity':['heartbeat','heart rate'],
 'clock':['clock','time gap','elapsed time','minutes'], 'watch':['watch','time gap'],
 'sun':['sun','sunlight','solar'],'sunrise':['sunrise'],'sunset':['sunset'],
 'moon':['moon','night sky'],'star':['star','stars'],
 'globe':['earth','planet','world'],
 'thermometer':['temperature','heats','heat','hotter','colder'],
 'cloud-lightning':['lightning','thunder','storm'],'zap':['lightning','electricity','energy'],
 'cloud-snow':['snow','ice','frozen','freezing'],
 'cloud-rain':['rain','rainfall'],'cloud-drizzle':['rain','drizzle'],
 'droplet':['water drop','droplet','water','tears'],'wind':['wind','gas','air'],
 'shield':['protect','protection'],
 'volume':['sound','volume'],'speaker':['sound','speaker'],
 'headphones':['headphones','listening'],'visibility':['eyes','vision'],
 'visibility-v2':['eyes','vision'],'visibility-v3':['eyes','vision'],
 'rotate-ccw':['counterclockwise'],'rotate-cw':['clockwise']}

def candidates(text,entries,last=None):
 text=' '+' '.join(re.findall('[a-z]+',text.lower()))+' '
 if set(text.split())&{'not','no','never','without'}:return []
 result=[]
 for e in entries:
  key=e['id'].removeprefix('ua-');phrases=ALIASES.get(key,e['phrases'])
  matches=[p for p in phrases if ' '+p+' ' in text]
  if matches and e['id']!=last:result.append((max(len(p.split()) for p in matches),e))
 return [e for _,e in sorted(result,key=lambda x:(-x[0],x[1]['id']))[:4]]
