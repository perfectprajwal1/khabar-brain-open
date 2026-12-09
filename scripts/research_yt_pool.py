import os
os.makedirs("research-out", exist_ok=True)
import os,json,urllib.request,urllib.parse,datetime,re,html,time,collections
key=os.environ['YT_API_KEY']
def g(path,**p):
    p['key']=key
    return json.load(urllib.request.urlopen('https://www.googleapis.com/youtube/v3/'+path+'?'+urllib.parse.urlencode(p),timeout=30))
after=(datetime.datetime.utcnow()-datetime.timedelta(days=60)).strftime('%Y-%m-%dT00:00:00Z')
LANES={'animal':['weird animal facts','strange animal adaptations','animals with unusual abilities','deadliest animals facts','bird facts amazing','insect facts shocking','ocean creatures facts','reptile snake facts','animal mimicry camouflage','baby animals facts'],
'space':['space facts mind blowing','planet facts shorts','black hole facts','solar system scale','astronaut facts','moon facts','mars facts','universe size facts','stars and galaxies facts','space mission facts'],
'earth':['volcano facts','earthquake facts shorts','ocean deep sea facts','weather extreme facts','mountains facts everest','rivers and caves facts','desert and ice facts','geology rocks minerals facts','natural wonders facts','climate and glaciers facts'],
'body':['human body facts','brain facts shorts','sleep facts','senses and eyes facts','newborn baby body facts','bones muscles facts','blood and heart facts','digestion and food science facts'],
'plant':['plant facts amazing','trees forest facts','carnivorous plants facts','flowers and fungi facts'],
'tech':['science experiment facts','inventions facts','physics facts shorts','chemistry facts shorts','everyday science why facts'],
'nepal':['nepal facts','himalaya facts','mount everest facts','nepali amazing facts','नेपाल तथ्य','अचम्मको तथ्य','विज्ञान तथ्य नेपाली']}
# GLM audit 2026-12-09 (pk 'follow everything glm last reply'): the 53 queries never rotated and
# at 100 units each twice a day they overrun the 10,000 daily quota. Deterministic daily rotation:
# each day runs one alternating half of every lane's queries (YT_POOL_HALF env overrides, 0/1).
allq=[(lane,q) for lane,qs in LANES.items() for q in qs]
half=int(os.environ.get('YT_POOL_HALF', str(datetime.datetime.utcnow().toordinal()%2)))
sel=[x for i,x in enumerate(allq) if i%2==half]
print('query half',half,'of 2:',len(sel),'of',len(allq),'queries this run')
vids={};used=0
for lane,q in sel:
        try: d=g('search',part='snippet',q=q+' shorts',type='video',videoDuration='short',order='viewCount',publishedAfter=after,maxResults=50)
        except Exception as e: print('fail',q,getattr(e,'code',e.__class__.__name__)); 
        else:
            used+=1
            for it in d.get('items',[]):
                vids.setdefault(it['id']['videoId'],{'lane':lane,'q':q,'title':html.unescape(it['snippet']['title']),'ch':it['snippet']['channelId']})
ids=list(vids)
for i in range(0,len(ids),50):
    for it in g('videos',part='statistics,contentDetails',id=','.join(ids[i:i+50]))['items']:
        v=vids[it['id']]; v['views']=int(it['statistics'].get('viewCount',0))
        m=re.fullmatch(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?',it['contentDetails']['duration']); h,mi,s=(int(x or 0) for x in m.groups()); v['secs']=h*3600+mi*60+s
chs=list({v['ch'] for v in vids.values()}); subs={}
for i in range(0,len(chs),50):
    for it in g('channels',part='statistics',id=','.join(chs[i:i+50]))['items']: subs[it['id']]=int(it['statistics'].get('subscriberCount',0))
pool=[];seen=set()
for k,v in vids.items():
    if v.get('secs',999)>60 or v.get('views',0)<20000: continue
    t=re.sub(r'#\w+|[^\w\u0900-\u097F ]+',' ',v['title']).lower(); t=' '.join(t.split())
    if len(t)<12 or t in seen: continue
    seen.add(t); v['id']=k; v['subs']=subs.get(v['ch'],0); v['vps']=round(v['views']/max(v['subs'],1),2); pool.append(v)
pool.sort(key=lambda x:(-x['vps'],-x['views']))  # GLM audit 2026-12-09: promote by views-per-subscriber (small channels with breakout velocity), views as tiebreak
json.dump(pool,open('research-out/pool.json','w'),ensure_ascii=False,indent=1)
print('searches',used,'raw',len(vids),'pool',len(pool),dict(collections.Counter(p['lane'] for p in pool)))
