"""Offline fallback: existing reviewed literal asset, otherwise complete narrated text card.
No new media request, invented diagram, shortened claim or approval flag.
"""
import json,sys
from pathlib import Path

def apply(t):
    report=[]
    for s in t['scenes']:
        if s.get('typography'):continue
        # An arbitrary scientific SVG is not automatically explanatory. Preserve
        # provenance in the report but prefer a readable exact-text fallback.
        if s.get('asset_source')=='bioicons':
            s.pop('svg_markup',None);s.pop('asset_source',None)
        asset=bool(s.get('sticker') or s.get('svg_markup') or (s.get('icon_key') and s['icon_key'] in t.get('icons',{})))
        if asset:
            s.pop('no_icon',None);s.pop('fallback_text',None)
            report.append({'scene':s['id'],'fallback':'existing-literal-asset'})
        else:
            text=s.get('narration',s.get('title','')).strip()
            if not text:raise ValueError('No complete spoken text for fallback')
            if ' '.join(text.lower().split())==' '.join(str(s.get('title','')).lower().split()):
                # pk 2026-12-10 via main: this card printed the spoken line a second time under
                # the headline, so every body card in run 48418238855 showed the same sentence
                # twice. Same words twice is not a visual; show no box and let the headline
                # carry the line. no_icon keeps the coverage gate honest.
                s.pop('fallback_text',None);s['no_icon']=True
                report.append({'scene':s['id'],'fallback':'none (the spoken line is already the headline)'})
                continue
            s['fallback_text']=text;s.pop('no_icon',None)
            report.append({'scene':s['id'],'fallback':'exact-spoken-text-card','text':text})
    t['offline_fallback_selection']=report
    return t

if __name__=='__main__':
    p=Path(sys.argv[1]);t=apply(json.loads(p.read_text()));p.write_text(json.dumps(t,indent=2))
    (p.parent/'offline-fallback.json').write_text(json.dumps(t['offline_fallback_selection'],indent=2))
    print('Offline scene fallbacks:',len(t['offline_fallback_selection']))
