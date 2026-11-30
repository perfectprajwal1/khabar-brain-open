"""Local keyword index for the single-style Phosphor-fill library. No model/network calls."""
import json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
ALIASES={
 'finance':['bank','wallet','currency-dollar','chart-line-up','coins'],
 'money':['coins','wallet','bank'], 'savings':['piggy-bank','bank'],
 'engineering':['hard-hat','bridge','ruler','buildings','gear'],
 'construction':['hard-hat','crane','bricks'], 'load':['barbell','scales'],
 'news':['newspaper','broadcast','microphone'], 'verified':['seal-check','check-circle'],
 'tech':['cpu','code','circuitry','device-mobile'], 'ai':['brain','robot'],
 'space':['planet','rocket','sun','moon'], 'orbit':['planet','sun'],
 'spin':['arrows-counter-clockwise','clock'], 'reverse':['arrow-u-up-left'],
 'biology':['dna','heartbeat','microscope'], 'health':['heartbeat','first-aid-kit'],
 'climate':['thermometer','cloud-sun','drop'], 'nature':['tree','leaf','flower'],
 'food':['bowl-food','fork-knife','carrot'], 'travel':['airplane','train','map-pin'],
 'law':['scales','gavel'], 'safety':['shield-check','warning'],
 'education':['graduation-cap','book-open'], 'time':['clock','timer','hourglass'],
 'water':['drop','waves'], 'electricity':['lightning','plug'],
}
def build():
 names=sorted(p.stem for p in (ROOT/'assets/icons/phosphor').glob('*.svg'))
 index={}
 for name in names:
  for token in name.split('-'):index.setdefault(token,[]).append(name)
 for term,icons in ALIASES.items():index[term]=[i for i in icons if i in names]+[i for i in index.get(term,[]) if i not in icons]
 return dict(style='phosphor-fill',license='MIT',fallback='info',count=len(names),keywords=index,allowlist=names)
def pick(phrase,limit=3,index=None):
 data=index or build();tokens=re.findall(r'[a-z0-9]+',phrase.lower());scores={}
 if phrase in data['allowlist']:scores[phrase]=100
 for token in tokens:
  for rank,name in enumerate(data['keywords'].get(token,[])):
   scores[name]=scores.get(name,0)+10+1/(rank+1)
 return sorted(scores,key=lambda x:(-scores[x],x))[:limit] or [data['fallback']]
if __name__=='__main__':
 d=build();(ROOT/'assets/icons/phosphor-index.json').write_text(json.dumps(d,indent=1));print('Indexed',d['count'],'icons;',len(d['keywords']),'keywords')
