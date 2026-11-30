import sys,pathlib,tempfile,io,json
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/'scripts'))
import pixabay_clips as p
calls=[]
def fake(url,timeout):
 calls.append(url);return io.BytesIO(json.dumps({'hits':[]}).encode())
with tempfile.TemporaryDirectory() as d:
 assert p.query('venus','rotating','space')=='venus rotating space'
 p.search('test','FAKE-KEY',d,opener=fake,clock=lambda:100)
 p.search('test','FAKE-KEY',d,opener=fake,clock=lambda:101)
 assert len(calls)==1
 assert 'FAKE-KEY' not in ''.join(x.read_text() for x in pathlib.Path(d).glob('*'))
 p.search('test','FAKE-KEY',d,opener=fake,clock=lambda:86501)
 assert len(calls)==2
 def fail(*a,**k): raise ValueError('secret')
 try: p.search('other','FAKE-KEY',d,opener=fail)
 except RuntimeError as e: assert 'secret' not in str(e)
 else: raise AssertionError('failure swallowed')
 h=dict(id=1,tags='venus space',pageURL='https://pixabay.com/videos/id-1/',user='fixture',videos={'small':dict(url='https://cdn.pixabay.com/test.mp4',width=1080,height=1920,size=20)})
 assert p.rank({'hits':[h]},'venus rotating space')[0][0]['id']==1
 assert p.rank({'hits':[h]},'finance bank')==[]
 e=p.download(h,h['videos']['small'],d,opener=lambda *a,**k:io.BytesIO(b'fixture'))
 assert e['rights_reviewed'] is False and e['frames_reviewed'] is False and len(e['sha256'])==64
print('OK mock-only Pixabay search cache, ranking, provenance, fail-closed review')
