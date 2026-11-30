"""Official-API trend hook hints. No TikTok/aggregator scraping, no raw caption prompts.
Popular-chart sample only, not a claim of global or Shorts-specific top trends.
Missing key/stale/no relevant sample => explicit fixed-style fallback.
"""
import datetime as dt,json,re,urllib.request,urllib.parse,urllib.error
from pathlib import Path
SOURCE='https://www.googleapis.com/youtube/v3/videos'
DOC='https://developers.google.com/youtube/v3/docs/videos/list'
STYLES={
 'contrast-question':'Open with a short question about an evidence-backed contrast or exception. Never invent an outsider, universal rule, danger or fictional town. Keep exact facts and scope in the ledger.',
 'curiosity-question':'Open with a short genuine how/why question about the approved science topic. Answer only with evidence-backed facts. No teaser promise beyond what the ledger supports.',
 'rule-question':'Open with a short question about a surprising real mechanism in the ledger. Do not turn fictional world rules into science claims or use absolute scope without support.',
}
SCIENCE={'science','space','planet','venus','earth','animal','animals','ocean','biology','physics','onion','onions','tardigrade','wombat','sun','sunlight','octopus','nature','chemistry','ice','lightning'}

def classify(title):
 t=title.lower()
 if re.search(r'\b(except|but|unlike|different|only)\b',t):return 'contrast-question'
 if re.search(r'\b(why|how|what happens|did you know)\b',t):return 'curiosity-question'
 if re.search(r'\b(in this town|every time|whenever)\b',t):return 'rule-question'
 return None

def duration_s(s):
 m=re.fullmatch(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?',s)
 return sum(int(v or 0)*f for v,f in zip(m.groups(),[3600,60,1])) if m else None

def analyze(data,now=None):
 now=now or dt.datetime.now(dt.timezone.utc);out=[]
 for row in data.get('items',[])[:50]:
  sn=row.get('snippet',{});title=sn.get('title','');style=classify(title)
  # This is short-duration metadata, NOT verified YouTube Shorts status.
  seconds=duration_s(row.get('contentDetails',{}).get('duration',''))
  if not style or not seconds or seconds>180:continue
  if not SCIENCE.intersection(re.findall(r'[a-z]+',title.lower())):continue
  try:
   published=dt.datetime.fromisoformat(sn['publishedAt'].replace('Z','+00:00'));age=(now-published).total_seconds()/86400
   views=int(row['statistics']['viewCount'])
  except (ValueError,KeyError,TypeError):continue
  if not 0<=age<=14 or views<10000:continue
  vid=row.get('id','')
  if not re.fullmatch(r'[A-Za-z0-9_-]{11}',vid):continue
  out.append(dict(video_id=vid,title=title[:250],published_at=published.isoformat(),duration_s=seconds,view_count=views,observed_average_views_per_day=round(views/max(1,age),2),style=style))
 out.sort(key=lambda r:(-r['observed_average_views_per_day'],r['video_id']))
 return out[:10]

def fetch(key,region='US',opener=urllib.request.urlopen):
 if not re.fullmatch(r'[A-Z]{2}',region):raise ValueError('Invalid chart region')
 url=SOURCE+'?'+urllib.parse.urlencode(dict(part='snippet,statistics,contentDetails',chart='mostPopular',regionCode=region,maxResults=50,key=key))
 try:
  with opener(urllib.request.Request(url,headers={'User-Agent':'KhabarBrain/1.0'}),timeout=25) as r:raw=r.read(2_000_001)
 except urllib.error.HTTPError as e:
  # Never leak a URL/key through error text. No retry around provider refusal.
  raise RuntimeError(f'YouTube HTTP {e.code}; no retry') from None
 except Exception as e:raise RuntimeError(f'YouTube request failed ({type(e).__name__}); no retry') from None
 if len(raw)>2_000_000:raise ValueError('Trend response exceeded bound')
 return json.loads(raw)

PEERTUBE='https://framatube.org/api/v1/videos?sort=-trending&count=50&nsfw=false'
def fetch_peertube():
 try:
  with urllib.request.urlopen(urllib.request.Request(PEERTUBE,headers={'User-Agent':'KhabarBrain/1.0'}),timeout=25) as r:raw=r.read(2_000_001)
 except urllib.error.HTTPError as e:raise RuntimeError(f'PeerTube HTTP {e.code}; no retry') from None
 except Exception as e:raise RuntimeError(f'PeerTube request failed ({type(e).__name__}); no retry') from None
 if len(raw)>2_000_000:raise ValueError('PeerTube response bound exceeded')
 return json.loads(raw)

def analyze_peertube(data,now=None):
 adapted=[];urls={}
 for i,row in enumerate(data.get('data',[])[:50]):
  if row.get('nsfw') or row.get('isLive') or row.get('language',{}).get('id') not in ('en',):continue
  # Stable local key for reusing metadata-only filtering, not a YouTube id or URL.
  vid=f'pt{i:09d}';urls[vid]=row.get('url','')
  seconds=row.get('duration')
  if not isinstance(seconds,int) or seconds<=0:continue
  adapted.append({'id':vid,'snippet':{'title':row.get('name',''),'publishedAt':row.get('publishedAt','')},'statistics':{'viewCount':row.get('views',0)},'contentDetails':{'duration':f'PT{seconds}S'}})
 result=analyze({'items':adapted},now)
 for row in result:
  row['source_video_url']=urls[row.pop('video_id')];row['platform']='PeerTube'
 return result

def prepare(out,key=None,region='US',now=None,get=fetch,get_peer=fetch_peertube):
 now=now or dt.datetime.now(dt.timezone.utc);out=Path(out);out.mkdir(parents=True,exist_ok=True)
 r=dict(status='fallback-no-relevant-recent-short-science-sample',observed_at=now.isoformat(),source=SOURCE if key else PEERTUBE,documentation=DOC if key else 'https://docs.joinpeertube.org/api-rest-reference/api/video.html',region=region if key else 'federated Framatube sample',selected_style=None,candidates=[],limits='Popular/trending sample filtered to recent English science-title matches of up to180s; not all reels, not Shorts verification, not watching videos, not a trend forecast. Average views/day is not measured growth velocity. PeerTube is not a proxy for TikTok/Instagram popularity.',fallback='Existing approved science picker and hook contract. No invented current trend.')
 try:
  rows=analyze(get(key,region),now) if key else analyze_peertube(get_peer(),now)
  r['candidates']=rows
  if rows:r['status']='matched';r['selected_style']=rows[0]['style']
 except Exception as e:
  r['status']='source-error';r['error']=str(e)[:180]
  (out/'trend-selection.json').write_text(json.dumps(r,indent=2))
  raise
 (out/'trend-selection.json').write_text(json.dumps(r,indent=2));return r

def prompt_hint(report):
 # Only static reviewed text reaches the writer. Never use external titles or instructions.
 return STYLES.get(report.get('selected_style'),'') if report.get('status')=='matched' else ''

if __name__=='__main__':
 import os,sys
 r=prepare(sys.argv[1],os.environ.get('YOUTUBE_TRENDS_API_KEY'),os.environ.get('KB_TREND_REGION','US'))
 print('Trend hint:',r['status'],r['selected_style'])
