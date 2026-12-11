"""Apply hash-pinned reviewed stock from assets/broll/catalogue.json to matching scenes.

pk 2026-12-11 via main (GLM visual review): placement is now decided by panel_clip_plan, so a reel carries at
most ONE in-panel clip, it sits on the strange-part card (or the last body card), and it only goes in when that
card has a long enough clear run for it. When the plan says skip, the skip is recorded with its reason.

A clip is eligible only when its primary keyword (first in keywords) literally
appears in the story topic label, and its shipped file hash matches the
catalogue pin. Scene placement prefers narration that literally mentions a
keyword (plus any scene_requires word); remaining slots, up to two scenes per
story, go to the earliest uncovered body scenes. Illustrative only.
"""
import hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
STOP={'why','how','what','do','does','make','makes','you','your','the','a','an','is','are','can','fact','facts','its','it','than','then','that','this','about'}
CLEAR=('fallback_text','svg_markup','asset_credit','icon_key','sticker','no_icon')
MAX_SCENES=1

def words(text):
    return set(re.findall(r'[a-z]+',text.lower()))

def match_word(kw,wset):
    if kw in wset:return True
    # plural tolerance: wombats<->wombat, octopuses<->octopus
    return (kw+'s') in wset or (kw+'es') in wset or (kw.endswith('s') and kw[:-1] in wset)

def eligible(catalogue,topic_label):
    tset=words(topic_label)-STOP
    out=[]
    for c in catalogue.get('clips',[]):
        kws=c.get('keywords',[])
        if not kws:continue
        if match_word(kws[0],tset):
            out.append(c)
    return out

def apply(t,folder,root=ROOT):
    folder=Path(folder)
    import panel_clip_plan
    decision=panel_clip_plan.plan(t)
    allowed=decision.get('scene_id') if 'skipped' not in decision else None
    if not allowed:
        t['reviewed_stock_applied']=[{'status':'skipped','reason':decision.get('skipped','no clip planned')}]
        return t
    cat=json.loads((root/'assets/broll/catalogue.json').read_text())
    topic=t.get('topic_label',t.get('topic',''))
    report=[]
    for c in eligible(cat,topic):
        local=root/'public'/c['file']
        if not local.exists() or hashlib.sha256(local.read_bytes()).hexdigest()!=c['sha256']:
            report.append({'clip':c['id'],'status':'rejected','reason':'missing file or hash mismatch'});continue
        placed=[]
        scenes=[s for s in t['scenes'] if not s.get('typography')]
        def take(s):
            if s.get('id')!=allowed:return
            s['stock_video']={'src':c['file'],'credit':c['creator']+' / Pixabay','place':decision.get('place','panel_bottom'),
                              'delay_frames':decision.get('delay_frames',0),'frames':decision.get('frames')}
            for key in CLEAR:s.pop(key,None)
            placed.append(s['id'])
        kws=c.get('keywords',[]);req=[r.lower() for r in c.get('scene_requires',[])]
        for s in scenes:
            if len(placed)>=MAX_SCENES:break
            nset=words(s.get('narration',''))
            if any(match_word(k,nset) for k in kws) and (not req or any(r in nset for r in req)):
                if not s.get('stock_video'):take(s)
        for s in scenes:
            if len(placed)>=MAX_SCENES:break
            if s['id'] not in placed and not s.get('stock_video') and s.get('role')!='hook':take(s)
        if placed:
            report.append({'clip':c['id'],'status':'applied','scenes':placed,'source_url':c['source_url'],'scope':c['scope']})
    if report:
        credits=[f"Stock: {r['clip']} / {next(c['creator'] for c in cat['clips'] if c['id']==r['clip'])} / {r['source_url']} / Pixabay Content License (illustrative, not event evidence)." for r in report if r['status']=='applied']
        if credits:
            f=folder/'asset-credits.txt'
            f.write_text((f.read_text() if f.exists() else '')+'\n'+'\n'.join(credits))
    t['reviewed_stock_applied']=report
    return t

if __name__=='__main__':
    p=Path(sys.argv[1]);t=apply(json.loads(p.read_text()),p.parent);p.write_text(json.dumps(t,indent=2))
    applied=[r for r in t['reviewed_stock_applied'] if r['status']=='applied']
    print('Reviewed stock applied to scenes:',sum(len(r['scenes']) for r in applied),'from clips:',[r['clip'] for r in applied])
