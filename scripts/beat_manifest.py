"""Validate explicit phrase-triggered motion against final word timestamps."""
import math,re
FPS=30
PRESETS={'iconPop':10,'cardSlide':15,'strikeThrough':12,'stampSlam':12,'countUp':18,'confetti':24}
def norm(s): return re.sub(r'[^a-z0-9]','',s.lower())
def resolve(beats,words,assets,claims):
    out=[];last=-999
    for b in beats:
        if b['preset'] not in PRESETS: raise ValueError('unknown preset')
        if b['asset'] not in assets: raise ValueError('unknown asset')
        if any(c not in claims for c in b.get('claims',[])): raise ValueError('unknown claim')
        matches=[w for w in words if w.get('line')==b['line'] and norm(w['w'])==norm(b['trigger'])]
        if len(matches)!=1: raise ValueError('missing or ambiguous trigger')
        ms=round(float(matches[0]['start'])*1000)
        if not math.isfinite(ms) or ms<0: raise ValueError('invalid time')
        frame=round(ms*FPS/1000)
        if frame<last: raise ValueError('overlapping hero events')
        if b['preset']=='countUp' and not b.get('meaningful_progression'): raise ValueError('counter implies false intermediate facts')
        length=PRESETS[b['preset']]
        out.append(dict(b,startMs=ms,startFrame=frame,durationFrames=length))
        last=frame+length
    return out
