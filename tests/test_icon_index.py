import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/'scripts'))
from icon_index import build,pick
x=build();assert x['count']>=1500
for topic in ('finance','engineering','space','health','news','education'):
 assert pick(topic)[0]!='info'
 assert all(n in x['allowlist'] for n in pick(topic))
assert pick('zzzzzznohit')==['info']
print('OK full local icon library, six niches and safe fallback')
