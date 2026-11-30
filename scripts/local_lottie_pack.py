"""Offline reviewed Lottie pack picker. No network, no fabricated match."""
import json, hashlib, re, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'engine'))
from lottie_check import validate

def pick(text, entries):
    normalized=' '.join(re.findall(r'[a-z]+',text.lower()))
    if set(normalized.split()) & {'not','no','never','without'}:
        return None
    for item in entries:
        if any((' '+phrase+' ') in (' '+normalized+' ') for phrase in item['phrases']):
            return item
    return None

def apply(timeline, root=ROOT, entries=None):
    if entries is None:entries=json.loads((root/'assets/animated/useanimations-all/manifest.json').read_text())['assets']
    from icon_candidates import candidates
    history=root/'assets/facts/used_history.json'
    last=json.loads(history.read_text()).get('last_icon') if history.exists() else None
    report=[];timeline['icons']={}
    for scene in timeline['scenes']:
        scene.pop('icon_key',None);scene.pop('svg_markup',None)
        if scene.get('typography'):
            report.append({'scene_id':scene['id'],'status':'kinetic-text'});continue
        options=candidates(scene.get('narration',scene.get('title','')),entries,last)
        item=options[0] if options else None
        if not item:
            scene['no_icon']=True
            report.append({'scene_id':scene['id'],'status':'no-icon','reason':'No reviewed literal concept match'});continue
        raw=(root/item['path']).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=item['sha256']:raise ValueError('Icon hash mismatch')
        validate(raw,'lottie')
        scene['icon_key']=item['id'];scene.pop('no_icon',None)
        data=json.loads(raw)
        def tint(x):
            if isinstance(x,dict):
                if x.get('ty') in ('st','fl') and not x.get('c',{}).get('a') and isinstance(x.get('c',{}).get('k'),list):
                    color=x['c']['k'];x['c']['k']=[1,220/255,0,color[3] if len(color)>3 else 1]
                for v in x.values():tint(v)
            elif isinstance(x,list):
                for v in x:tint(v)
        tint(data)
        timeline['icons'][item['id']]=data
        last=item['id']
        report.append({'scene_id':scene['id'],'status':'selected','asset_id':item['id'],'candidates':[x['id'] for x in options],'tie_break':'longest literal alias, then asset id; exclude immediately previous selected icon','meaning':item['meaning'],'source_url':item['source_url'],'license':item['license']})
    timeline['local_icon_selection']=report
    return timeline

if __name__=='__main__':
    p=Path(sys.argv[1]);t=apply(json.loads(p.read_text()));p.write_text(json.dumps(t,indent=2))
    print(json.dumps(t['local_icon_selection'],indent=2))
