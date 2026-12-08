import os
os.makedirs("research-out", exist_ok=True)
import sys,json,re;sys.path.insert(0,'scripts')
from research_llm import llm
import research_wow as rw, research_cards as rc
res=json.load(open('research-out/one_all.json'))
cards=[]
for t,v in res.items():
    for g in v['found']:
        if 's' in g:
            c=rc.make_true_card(t,g['s'],g['s'],g['u'],v['lane']); cards.append(c)
rw.SCORE_PROMPT=rw.SCORE_PROMPT.replace('Boring technical sentences','Sentences that are citations, lab methods, navigation text, incomplete, or need other context to make sense also score 1. Boring technical sentences')
scored=[]
for i in range(0,len(cards),25):
    scored+=rw.score_cards(cards[i:i+25],llm,min_score=7)
print(len(cards),'sentences',len(scored),'scored 7+')
ne=[x for x in (rw.to_nepali(c,llm) for c in scored[:14]) if x]
json.dump({'scored':scored,'ne':ne},open('research-out/scored1.json','w'),ensure_ascii=False,indent=1)
for c in scored: print(c['wow'],c['topic'],'|',c['claim'][:150],'|',c['source_org'])
print(len(ne),'nepali')
