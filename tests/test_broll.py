import sys,tempfile,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/'scripts'))
import broll
with tempfile.NamedTemporaryFile() as f:
    e=dict(id='x',path=f.name,source_url='https://example.invalid/item',license_url='https://example.invalid/license',credit='Test fixture',tags=['finance'],license_checked_at='2026-11-23',cost=0,commercial_ok=True,rights_reviewed=True,frames_reviewed=True)
    assert broll.pick([e],['space'])==[]
    assert broll.pick([e],['finance'])==[e]
    for k,v in [('cost',2),('commercial_ok',False),('rights_reviewed',False),('license_url','')]:
        assert broll.pick([dict(e,**{k:v})],['finance'])==[]
    p=broll.plan([e],[dict(start=i*3,line=i+1) for i in range(8)],24)
    assert len(p)==1 and p[0]['start']>=3 and p[0]['end']<=21
    broll.validate_timeline(p,24)
    try: broll.validate_timeline([dict(e,start=4,end=25,offset=0)],24)
    except ValueError: pass
    else: raise AssertionError('bad timing accepted')
print('OK broll licensing, topic match and timeline')
