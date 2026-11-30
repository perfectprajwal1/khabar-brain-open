"""Reusable manifest scene validation + deterministic draft planner. No remote calls."""
from pathlib import Path
from beat_manifest import resolve,norm
from icon_index import build,pick

def suggest(script,words,title,claims,source):
    data=build();beats=[];last=-100
    for line in script['lines']:
        ws=[w for w in words if w.get('line')==line['n']]
        # Prefer key nouns with explicit icon matches, avoid ambiguous trigger words.
        candidates=[w for w in ws if pick(w['w'])[0]!='info' and sum(norm(v['w'])==norm(w['w']) for v in ws)==1]
        if not candidates:candidates=[w for w in ws if len(norm(w['w']))>3 and sum(norm(v['w'])==norm(w['w']) for v in ws)==1]
        if not candidates:continue
        w=candidates[0]
        if w['start']<last+.5:continue
        icon=pick(line['text'])[0];last=w['start']
        beats.append(dict(line=line['n'],trigger=w['w'],preset='iconPop',asset=icon,claims=line.get('claims',[]),label=line['text']))
    return dict(version=1,title=title,theme='red-gradient',claims=list(claims),beats=beats,source=source,face_mode='static-preview')

def validate(scene,words,duration):
    if scene.get('version')!=1:raise ValueError('unsupported scene version')
    if scene.get('theme')!='red-gradient':raise ValueError('unknown theme')
    if not scene.get('title') or len(scene['title'])>70:raise ValueError('bad title')
    if len(scene['beats'])>20:raise ValueError('too many beats')
    assets=set(build()['allowlist']);claims=set(scene['claims'])
    resolved=resolve(scene['beats'],words,assets,claims)
    for b in resolved:
        if len(b.get('label',''))>160:raise ValueError('label too long')
        if b['startMs']/1000>=duration:raise ValueError('trigger outside reel')
        if b['preset']=='countUp':raise ValueError('countUp disabled for factual scene')
        if b['preset']=='confetti':raise ValueError('confetti not in current renderer')
        if b['preset']=='strikeThrough' and not b.get('rejection'):raise ValueError('strike needs explicit rejected statement')
    if not scene.get('source',{}).get('publisher') or not scene['source'].get('quote') or not scene['source'].get('url'):raise ValueError('source required')
    return resolved
