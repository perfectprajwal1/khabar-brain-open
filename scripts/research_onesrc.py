import os
os.makedirs("research-out", exist_ok=True)
import sys,json,time,signal,re;sys.path.insert(0,'scripts');sys.path.insert(0,'validator')
import research_verify as rv, discover_facts as df, research_cards as rc
PT=json.load(open('research-out/pool_topics.json'))
extra={'Jupiter':'space','Voyager 1':'space','Solar System':'space','Exoplanet':'space','Newborn':'body','Human brain':'body','Elephant':'animal','Octopus':'animal','Pelican':'animal','Peregrine falcon':'animal','Common krait':'animal','Snailfish':'animal','Tiger':'animal','Honey bee':'animal','Blue whale':'animal','Giraffe':'animal','Platypus':'animal','Axolotl':'animal','Mount Everest':'earth','Milky Way':'space','Andromeda Galaxy':'space','Mimic octopus':'animal'}
T=[(k,v['lane']) for k,v in PT.items()]+[(k,v) for k,v in extra.items() if k not in PT]
T=[t for t in T if t[0] not in ('Patent','Match','Empty boat','Cyclone Arnab','Seismic performance','NVS-03','Kumari (goddess)','Kumari','Withania somnifera','Archerfish','Vomiting')]
a,b=int(sys.argv[1]),int(sys.argv[2])
try: res=json.load(open('research-out/one_%d.json'%a))
except Exception: res={}
class TO(Exception): pass
def h(*x): raise TO()
signal.signal(signal.SIGALRM,h)
for t,l in T[a:b]:
    signal.alarm(40); got=[]
    try:
        links=[u for u in df.wiki_extlinks(t,domains=None,limit=40) if rc.source_tier(u)=='major'][:6]
        for u in links:
            time.sleep(0.3)
            try: txt=df.fetch(u)
            except Exception: continue
            for s in rv.sentences(txt):
                if re.search(r'\d',s) and rv.anchored(t,s) and rc.true_weird_ok(s,s,u,list(rv.subject_words(t)))[0] and len(got)<4 and not any(s==g['s'] for g in got):
                    got.append({'s':s,'u':u})
    except BaseException as e: got.append({'err':type(e).__name__})
    signal.alarm(0)
    res[t]={'lane':l,'found':got}; json.dump(res,open('research-out/one_%d.json'%a,'w'),ensure_ascii=False,indent=1)
    print(t,len(got),flush=True)
