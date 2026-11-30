import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/'scripts'))
from beat_manifest import resolve
w=[dict(w='spin',line=1,start=.35)]
b=dict(line=1,trigger='spin',preset='iconPop',asset='planet',claims=['c1'])
r=resolve([b],w,{'planet'},{'c1'});assert r[0]['startFrame']==10 and r[0]['startMs']==350
for k,v in [('trigger','missing'),('asset','missing'),('preset','other'),('claims',['c2']),('preset','countUp')]:
 try: resolve([dict(b,**{k:v})],w,{'planet'},{'c1'})
 except ValueError: pass
 else: raise AssertionError(k)
try: resolve([b,b],w,{'planet'},{'c1'})
except ValueError: pass
else: raise AssertionError('overlap')
print('OK beat manifest trigger, assets, claims, overlap, counter guard')
