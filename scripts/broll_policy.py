"""Fail-closed, topic-independent stock-footage policy. Scores require reviewed evidence.
No visual detector is claimed: missing frame/entity checks produce rejection.
"""
import re,math,hashlib,json,subprocess
from pathlib import Path
CLASSES={'CONCRETE_ACTION','SETTING','ABSTRACT','NUMBER','SOURCE','QUOTE','CAVEAT','CTA'}
CHECKS=('entity_verified','action_verified','frames_reviewed','no_subject_conflict','no_direction_conflict','no_faces','no_prominent_people','no_readable_text','no_logos','no_watermark','no_black_frames','no_frozen_frames','flash_safe','rights_reviewed','commercial_ok')
WEIGHTS={'subject':.40,'action':.25,'frame_relevance':.20,'crop':.10,'freshness':.05}
KINDS={'space':(2,1.0,1.4),'science':(2,1.0,1.4),'animals':(2,1.0,1.6),'nature':(2,1.0,1.6),'history':(2,1.0,1.5),'places':(2,1.0,1.5),'money':(1,.8,1.2),'business':(1,.8,1.2),'technology':(2,.8,1.4),'people':(1,.8,1.0),'emotions':(1,.8,1.0),'news':(1,.8,1.2),'abstract':(1,.8,1.0)}
SENSITIVE={'health','finance','violence','crime','election','breaking_news'}
def query(spec,synonyms=None,reject=()):
    synonyms=synonyms or {};parts=[]
    for k in ('subject','action','setting','shot_type','exact_entity','direction'):
        v=str(spec.get(k,'')).strip()
        if not v:continue
        if not re.fullmatch(r'[A-Za-z0-9 ,\-]+',v):raise ValueError('English query fields only')
        # Synonyms are explicit, never a model-generated broadening.
        parts.append(synonyms.get(v,v))
    if not spec.get('subject') or not spec.get('action'):raise ValueError('subject/action required')
    if spec.get('exact_entity') and synonyms.get(spec['exact_entity'],spec['exact_entity'])!=spec['exact_entity']:raise ValueError('exact entity cannot broaden')
    q=' '.join(dict.fromkeys(parts))
    if any(re.search(r'\b'+re.escape(x)+r'\b',q,re.I) for x in reject):raise ValueError('rejected query term')
    if len(q)>100:raise ValueError('query too long, do not silently truncate entity')
    return q

def protections(words,clauses):
    spans=[]
    for c in clauses:
        if c['class'] not in CLASSES:raise ValueError('unknown clause class')
        if c['class'] in ('NUMBER','SOURCE','CAVEAT'):spans.append((c['start'],c['end'],'protected clause'))
    units={'percent','percentage','dollars','rupees','days','hours','years','km','kg','mph','celsius','usd','npr','million','billion','meters','metres'}
    for w in words:
        token=w['w'].lower().strip('.,!?')
        if re.search(r'[0-9%$€£₹]',token) or token in units or w.get('named_entity') or w.get('protected') or any(w.get(k) for k in ('comparison','negation','caveat','source','main_claim','date','currency','unit')):
            spans.append((max(0,w['start']-.4),w['end']+.4,'number/unit/entity'))
    return spans

def review_clip(clip,topic):
    errors=[]
    for k in CHECKS:
        if clip.get(k) is not True:errors.append('unverified or failed: '+k)
    if clip.get('direction_sensitive') and clip.get('direction_metadata_verified') is not True:errors.append('direction needs verified metadata or original diagram')
    if topic in SENSITIVE and (clip.get('no_graphic_content') is not True or clip.get('no_event_implication') is not True):errors.append('sensitive-topic review missing')
    for k in ('provider','asset_id','source_url','creator','license','query','date','file_hash'):
        if not clip.get(k):errors.append('provenance missing: '+k)
    if clip.get('subject_claim_spoken_before') is not True:errors.append('subject and claim not confirmed spoken before insert')
    if clip.get('atmosphere_not_evidence') is not True:errors.append('stock must be atmosphere, not evidence')
    if clip.get('cgi') and clip.get('clearly_illustrative') is not True:errors.append('CGI not clearly illustrative')
    if clip.get('relevance_reviewed',0)<.80:errors.append('relevance below .80 or unreviewed')
    if clip.get('cost')!=0:errors.append('not confirmed free')
    if clip.get('media',{}).get('portrait_crop_ok') is not True or clip.get('media',{}).get('frame_rate_ok') is not True:errors.append('unverified/insufficient crop resolution or fps')
    if clip.get('illustrative_label') is not True or clip.get('end_credit') is not True:errors.append('illustrative label/end credit not confirmed')
    scores=clip.get('scores',{})
    if clip.get('score_reviewed') is not True:errors.append('scores not reviewed')
    if any(not isinstance(scores.get(k),(int,float)) or not math.isfinite(scores[k]) or not 0<=scores[k]<=1 for k in WEIGHTS):errors.append('missing/invalid score');score=0
    else:
        score=sum(scores[k]*v for k,v in WEIGHTS.items())
        if score<.78 or scores['subject']<.90 or scores['action']<.70:errors.append('below acceptance thresholds')
    return dict(accepted=not errors,score=round(score,4),errors=errors)

def plan(clauses,words,candidates,duration,topic='general'):
    protected=protections(words,clauses);accepted=[];reports=[];total=0
    maxclips,low,high=KINDS.get(topic,(3,.8,1.8))
    # Every candidate explicitly carries a clip review and proposed interval.
    for c in sorted(candidates,key=lambda x:x['start']):
        r=review_clip(c,topic);a,b=c['start'],c['end'];reasons=r['errors'][:]
        containing=[x for x in clauses if x['start']<=a and b<=x['end']]
        if not containing or any(x['class'] not in ('CONCRETE_ACTION','SETTING') for x in containing):reasons.append('clause not eligible')
        if not (a>=2 and b<=duration-1.5):reasons.append('hook/end protected')
        if not low-1e-6<=b-a<=min(high,2)+1e-6:reasons.append('duration outside per-kind range')
        if any(a<y and b>x for x,y,_ in protected):reasons.append('protected speech overlap')
        if accepted and a-accepted[-1]['end']<4:reasons.append('less than 4s separation')
        if len(accepted)>=maxclips or total+b-a>6:reasons.append('clip budget exceeded')
        if c.get('speed',1)!=1 or c.get('reverse',False):reasons.append('speed/reversal forbidden')
        reports.append(dict(asset_id=c.get('asset_id'),start=a,end=b,accepted=not reasons,score=r['score'],reasons=reasons))
        if not reasons:accepted.append(c);total+=b-a
    return dict(clips=accepted,report=reports,protected=protected,total_seconds=round(total,3),kind=topic,kind_limits=dict(max_clips=maxclips,min_seconds=low,max_seconds=high,gap_seconds=4),fallback='face plus animated icons',status='reviewed' if candidates else 'no qualifying footage')

def media_metadata(path):
    d=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_streams','-of','json',path]))['streams'][0]
    n,m=map(int,d['avg_frame_rate'].split('/'));fps=n/m if m else 0
    # Landscape fill must retain enough pixels for an actual portrait crop.
    crop_width=min(d['width'],d['height']*9/16);crop_height=min(d['height'],d['width']*16/9)
    return dict(width=d['width'],height=d['height'],fps=fps,portrait_crop_ok=crop_width>=720 and crop_height>=1280,frame_rate_ok=fps>=24,file_hash=hashlib.sha256(Path(path).read_bytes()).hexdigest())
