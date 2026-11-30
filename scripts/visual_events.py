"""Deterministic editorial cadence, not a retention or truth detector."""
import math

def plan_events(words,duration,interval=1.8):
    if not 1.5<=interval<=2:raise ValueError('cadence must be 1.5-2 seconds')
    events=[]
    for i in range(math.ceil(duration/interval)):
        t=round(i*interval,3)
        word=next((w for w in words if w['start']<=t<w['end']),None)
        events.append(dict(time=t,kind='phrase_focus' if i%2 else 'row_focus',line=word.get('line') if word else None,word=word.get('w') if word else None,intent='focus the current supported thought',source='deterministic cadence; needs visual review'))
    return dict(version=1,interval=interval,events=events,note='Editorial plan only; actual renderer must apply and review it.')

def draw_phrase_event(image,words,t,font,y=365):
    """One supported three-word focus per cadence; no invented text/numbers."""
    from PIL import ImageDraw
    phase=t%1.8;anchor=t-phase
    wi=next((i for i,w in enumerate(words) if w['end']>anchor),len(words)-1)
    if wi<0:return image
    line=[w for w in words if w.get('line')==words[wi].get('line')]
    pos=line.index(words[wi]);start=min(pos,max(0,len(line)-3))
    group=line[start:start+3]
    text=' '.join(w['w'] for w in group)
    if not text:return image
    d=ImageDraw.Draw(image);size=28
    while d.textlength(text,font=font(size))>450 and size>16:size-=1
    z=min(1,phase/.26);offset=int(14*(1-z)**3)
    d.rounded_rectangle((24,y-5,510,y+43),radius=10,fill='#080501')
    d.rectangle((24,y-5,28,y+43),fill='#FF3043')
    d.text((42,y+offset),text,font=font(size),fill='#FFDC00')
    return image
