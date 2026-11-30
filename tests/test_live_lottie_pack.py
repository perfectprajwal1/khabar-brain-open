import json,sys,unittest,tempfile
from pathlib import Path
R=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(R/'scripts'))
from live_lottie_pack import download,Stop,CATALOG
class LivePack(unittest.TestCase):
 def catalog(self,extra=None):
  d={'license':{'name':'MIT'},'icons':[{'id':'clock','title':'Clock','lottie':'https://useanimations.com/icons/clock.json'}]}
  if extra:d['icons'][0].update(extra)
  return json.dumps(d).encode()
 def test_cache_and_provenance(self):
  calls=[]
  def get(u):
   calls.append(u)
   return self.catalog() if u==CATALOG else (R/'assets/animated/useanimations/clock.json').read_bytes()
  with tempfile.TemporaryDirectory() as p:
   story={'scenes':[{'title':'Watch the clock.'}]}
   a=download(story,p,get);b=download(story,p,get)
   self.assertEqual(len(calls),2);self.assertEqual(a[0]['sha256'],b[0]['sha256']);self.assertEqual(a[0]['license'],'MIT')
 def test_no_match_no_asset_request(self):
  calls=[]
  def get(u):calls.append(u);return self.catalog()
  with tempfile.TemporaryDirectory() as p:
   self.assertEqual(download({'scenes':[{'title':'Octopus gills.'}]},p,get),[]);self.assertEqual(calls,[CATALOG])
 def test_external_url_refused(self):
  with tempfile.TemporaryDirectory() as p:
   with self.assertRaises(Stop):download({'scenes':[{'title':'clock'}]},p,lambda u:self.catalog({'lottie':'https://evil.invalid/a.json'}))
 def test_error_no_retry(self):
  calls=[]
  def get(u):calls.append(u);raise Stop('429')
  with tempfile.TemporaryDirectory() as p:
   with self.assertRaises(Stop):download({'scenes':[]},p,get)
   self.assertEqual(len(calls),1)
