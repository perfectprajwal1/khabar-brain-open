import sys,unittest,tempfile,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'validator')]
from fact_rules import check_fact,required_sources,strong_source
from two_step_script import validate_ledger
from fetched_quote_bank import resolve
from free_music import select,prepare
from stock_motion import reviewed_plan
class PolicyMusicStock(unittest.TestCase):
 def test_one_strong_plain_source(self):
  q='Onions release enzymes when their cells are cut.';u='https://www.nasa.gov/example';p=[{'url':u,'text':q+' Extra source context.'*40}]
  c={'id':'c1','text':q,'sources':[{'publisher':'NASA','url':u,'quote':q}]}
  self.assertEqual(validate_ledger({'topic':'onions','claims':[c,{'id':'c2','text':'Their cells are cut.','sources':[{'publisher':'NASA','url':u,'quote':q}]}]},p),[])
 def test_unknown_plain_source_rejected(self):
  q='Onions release enzymes when their cells are cut.';u='https://random.invalid/x';e,_=check_fact({'claim':q,'sources':[{'org':'X','url':u,'quotes':[q]}]},{u:{'status':'ok','text':q*30}});self.assertTrue(any('strong' in x for x in e))
 def test_number_still_two(self):
  for x in ['three hearts','243 days','one rotation','8.3 minutes']:self.assertEqual(required_sources(x),2)
  u='https://nasa.gov/x';q='The rotation takes 243 days.';e,_=check_fact({'claim':q,'sources':[{'org':'NASA','url':u,'quotes':[q]}]},{u:{'status':'ok','text':q*30}});self.assertTrue(any('2 or more' in x for x in e))
 def test_blocked_page_stays_blocked(self):
  e,_=check_fact({'claim':'Onions cause tears.','sources':[{'org':'NASA','url':'https://nasa.gov/x','quotes':['Onions cause tears when cut.']}]},{'https://nasa.gov/x':{'status':403,'text':'x'*1000}});self.assertTrue(any('UNVERIFIED' in x for x in e))
 def test_single_id_resolves_original(self):
  bank={'p0s0':{'publisher':'NASA','url':'https://nasa.gov','quote':'Saved exact sentence.'}}
  self.assertEqual(resolve({'claims':[{'id':'c1','text':'Saved exact sentence.','quote_ids':['p0s0']}]},bank)['claims'][0]['sources'][0]['quote'],'Saved exact sentence.')
 def test_music_selection_and_provenance(self):
  self.assertEqual(select('internet technology'),'technology')
  self.assertEqual(select('Why onions make you cry'),'curious')
  def fetch(url,cap):return json.dumps([{'title':'Sneaky Snitch','filename':'Sneaky Snitch.mp3','isrc':'USUAN1100772'}]).encode() if url.endswith('pieces.json') else b'test fixture only'
  with tempfile.TemporaryDirectory() as d:
   m=prepare('onions',d,fetch=fetch,root=d);self.assertEqual(m['cost'],0);self.assertIn('Attribution',m['credit']);self.assertTrue(m['sha256'])
 def test_music_identity_drift_stops(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(ValueError):prepare('onions',d,fetch=lambda u,c:b'[]',root=d)
 def test_reviewed_pixabay_music_preferred(self):
  from pathlib import Path as P
  from free_music import reviewed
  cat=json.loads((P(__file__).resolve().parents[1]/'assets/music/catalogue.json').read_text())
  self.assertEqual({t['mood'] for t in cat['tracks']},{'curious','bright','technology'})
  for t in cat['tracks']:
   self.assertEqual(len(t['sha256']),64);self.assertTrue(t['cdn_url'].startswith('https://cdn.pixabay.com/'))
   self.assertFalse(t['content_id_registered'])
   self.assertIn('via Pixabay',t['credit']);self.assertIn(t['page_url'],t['credit'])
  with tempfile.TemporaryDirectory() as d:
   m=prepare('Why onions make you cry',d,fetch=lambda u,c:(_ for _ in ()).throw(AssertionError('network must not be called for reviewed music')))
   self.assertEqual(m['provider'],'pixabay');self.assertEqual(m['cost'],0)
   self.assertIn('via Pixabay',m['credit']);self.assertIn('pixabay.com/music/',m['source_url'])
 def test_incompetech_fallback_without_catalogue(self):
  def fetch(url,cap):return json.dumps([{'title':'Sneaky Snitch','filename':'Sneaky Snitch.mp3','isrc':'USUAN1100772'}]).encode() if url.endswith('pieces.json') else b'test fixture only'
  with tempfile.TemporaryDirectory() as d:
   m=prepare('onions',d,fetch=fetch,root=d)
   self.assertEqual(m['provider'],'incompetech');self.assertEqual(m['creator'],'Kevin MacLeod');self.assertIn('Attribution',m['credit'])
 def test_stock_no_review_no_clip(self):
  self.assertEqual(reviewed_plan({},30)['clips'],[])
  self.assertEqual(reviewed_plan({'candidates':[{'path':'/nonexistent','start':3,'end':4}]},30)['clips'],[])

 def test_ffmpeg_mix_executes(self):
  import subprocess
  from free_music import mix
  with tempfile.TemporaryDirectory() as d:
   a=Path(d)/'voice.wav';b=Path(d)/'bed.wav';o=Path(d)/'mix.wav'
   for path,freq in [(a,400),(b,200)]:subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',f'sine=frequency={freq}:duration=2',str(path)],check=True)
   self.assertAlmostEqual(mix(a,b,o),2,places=1);self.assertGreater(o.stat().st_size,1000)
