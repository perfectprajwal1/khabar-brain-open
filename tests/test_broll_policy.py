import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/'scripts'))
from broll_policy import *
c={k:True for k in CHECKS};c.update(provider='fixture',asset_id='x',source_url='fixture',creator='test',license='fixture',query='test',date='2026-11-24',file_hash='hash',cost=0,score_reviewed=True,scores=dict(subject=1,action=1,frame_relevance=1,crop=1,freshness=1),start=3,end=4,media=dict(portrait_crop_ok=True,frame_rate_ok=True),illustrative_label=True,end_credit=True,subject_claim_spoken_before=True,atmosphere_not_evidence=True,relevance_reviewed=.9)
clauses=[dict(start=0,end=20,**{'class':'CONCRETE_ACTION'})]
assert plan(clauses,[],[c],20)['clips']
assert not plan(clauses,[dict(w='243',start=3.9,end=4.2)],[c],20)['clips']
assert not plan([dict(start=0,end=20,**{'class':'ABSTRACT'})],[],[c],20)['clips']
assert not review_clip(dict(c,entity_verified=False),'general')['accepted']
assert not review_clip(dict(c,scores=dict(subject=.89,action=1,frame_relevance=1,crop=1,freshness=1)),'general')['accepted']
assert not review_clip(c,'finance')['accepted']
assert len(plan(clauses,[],[c,dict(c,start=4.5,end=5.5)],20)['clips'])==1
try:query(dict(subject='Venus',action='rotates',exact_entity='Venus'),{'Venus':'planet'})
except ValueError:pass
else:raise AssertionError('entity broadened')
print('OK topic-independent stock gates, spans, thresholds, spacing and exact entity')

assert not plan(clauses,[],[dict(c,end=4.5)],20,topic='money')['clips']
assert not review_clip(dict(c,subject_claim_spoken_before=False),'general')['accepted']
assert not review_clip(dict(c,cgi=True,clearly_illustrative=False),'general')['accepted']
assert not plan(clauses,[dict(w='not',start=3.5,end=3.8,negation=True)],[c],20)['clips']
