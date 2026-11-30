"""Select locally licensed clips, then cut between face beats with voiceover unchanged.
No web scraping, paid download, account creation, or automatic licence inference.
Only reviewed catalogue entries with a commercial-use licence and local files qualify.
"""
from pathlib import Path
import math

def validate(entry):
    errors=[]
    for k in ('id','path','source_url','license_url','credit','tags','license_checked_at'):
        if not entry.get(k): errors.append('missing '+k)
    if entry.get('cost') != 0: errors.append('not confirmed free')
    if entry.get('commercial_ok') is not True: errors.append('commercial use not confirmed')
    if entry.get('rights_reviewed') is not True: errors.append('item rights not reviewed')
    if entry.get('frames_reviewed') is not True: errors.append('sampled frames not reviewed')
    if not Path(entry.get('path','')).is_file(): errors.append('local clip missing')
    return errors

def pick(catalogue, topic_tags):
    tags={t.casefold() for t in topic_tags}
    candidates=[]
    for e in catalogue:
        overlap=tags.intersection(t.casefold() for t in e.get('tags',[]))
        if overlap and not validate(e): candidates.append((len(overlap),e['id'],e))
    return [e for _,_,e in sorted(candidates,key=lambda x:(-x[0],x[1]))]

def plan(candidates, words, duration):
    # Retain the opening and closing face. Cut on spoken line boundaries;
    # underlying voiceover and face timecode keep running, no lip-sync retiming.
    starts=sorted({float(w['start']) for i,w in enumerate(words) if w.get('line') and (i==0 or w.get('line')!=words[i-1].get('line'))})
    out=[]
    for e,t in zip(candidates, [t for t in starts if 3<=t<=duration-3]):
        out.append(dict(e,start=t,end=min(t+1.2,duration-3),offset=0,layout='full'))
        if len(out)==3: break
    return out

def validate_timeline(entries,duration):
    for e in entries:
        errs=validate(e)
        a,b,o=(float(e.get(k,-1)) for k in ('start','end','offset'))
        if not all(math.isfinite(x) for x in (a,b,o)) or not (0<=a<b<=duration and o>=0): errs.append('bad timing')
        if not 0.7<=b-a<=1.5: errs.append('clip too long')
        if errs: raise ValueError('; '.join(errs))
    return entries
