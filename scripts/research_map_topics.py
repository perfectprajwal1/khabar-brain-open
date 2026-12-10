import os
os.makedirs("research-out", exist_ok=True)
import sys,json,re;sys.path.insert(0,'scripts')
from research_llm import llm
pool=json.load(open('research-out/pool.json'))
import random; random.seed(2)
# top 60 by views plus 60 random small-channel winners, english-ish titles only
top=[p for p in pool if re.search(r'[A-Za-z]{4}',p['title'])]
small=[p for p in top[60:] if p['subs']<50000]
sel=top[:60]+random.sample(small,min(60,len(small)))
topics={}
for i in range(0,len(sel),30):
    chunk=sel[i:i+30]
    P='For each YouTube Short title, give the single best English Wikipedia article title for its factual subject (a concrete subject: an animal, place, object, body part or process, a natural phenomenon, a spacecraft or science concept, or something that hits the viewer directly such as a household bill, price, tax, tariff, income, remittance, bank, road, bridge, drain, dam, water supply, food, or a health and body topic). Use null if it is entertainment, a person, a product, a joke or has no clear subject.\nReturn ONLY JSON {"items":[{"n":1,"wiki":"Title or null"}]}\n'+'\n'.join('%d. %s'%(j+1,c['title'][:90]) for j,c in enumerate(chunk))
    try:
        items=json.loads(re.search(r'\{.*\}',llm(P),re.S).group(0))['items']
    except Exception as e: print('fail',e); continue
    for it in items:
        w=it.get('wiki'); n=it.get('n')
        if w and w!='null' and isinstance(n,int) and 1<=n<=len(chunk): topics.setdefault(w,{'lane':chunk[n-1]['lane'],'views':chunk[n-1]['views'],'yt':chunk[n-1]['title']})
json.dump(topics,open('research-out/pool_topics.json','w'),ensure_ascii=False,indent=1)
print(len(topics)); print(list(topics)[:40])
