import unittest,sys,json,tempfile,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
from fluent_search import select,ROOT,retrieve
from two_step_script import unsupported_guarantees,validate_ledger
from svg_catalogue import credit
class Sources(unittest.TestCase):
 def test_exact_subject(self):
  e=[{'subject':'Brain'},{'subject':'Rain'},{'subject':'Octopus'}]
  self.assertEqual(select('A brain at work',e),[e[0]])
  self.assertEqual(select('No octopus here',e),[])
  self.assertEqual(select('octopuses',e),[])
 def test_cap(self):self.assertEqual(len(select('a b c d e',[{'subject':s} for s in 'abcde'])),3)
 def test_no_garlic_guarantee(self):self.assertTrue(unsupported_guarantees([{'text':'You can chop garlic without crying.','claims':['c3']}],[{'id':'c3','text':'Garlic lacks this chemical.'}]))
 def test_insufficient_ledger(self):self.assertTrue(validate_ledger({'claims':[]},[]))
 def test_openmoji_credit(self):
  c=credit({'subject':'octopus','creator':'Artist','license':'CC-BY-SA-4.0','source_url':'https://example.invalid'})
  self.assertIn('https://creativecommons.org/licenses/by-sa/4.0/',c)
 def test_lfs_integrity_stop(self):
  e=next(x for x in json.loads((ROOT/'assets/animated/fluent/catalogue.json').read_text())['assets'] if x['subject']=='Octopus')
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(ValueError):retrieve(e,d,lambda u,n:b'invalid pointer')
 def test_source_priority(self):
  from visual_source_rules import choose
  e={'subject':'octopus'}
  self.assertEqual(choose([('fluent',e),('bioicons',e),('openmoji',e)])[0],'bioicons')
  self.assertIsNone(choose([('openmoji',e)],has_icon=True))
  self.assertEqual(choose([('openmoji',e)])[0],'openmoji')
 def test_openmoji_enabled_catalogue(self):
  from svg_catalogue import catalog
  self.assertTrue(any(e['subject']=='octopus' for e in catalog('openmoji')['assets']))
 def test_numbers_not_erased_from_subject(self):
  self.assertEqual(select('test tube',[{'subject':'1 5 TUBE'}]),[])
class RejectedAssetFallback(unittest.TestCase):
 def test_gate_rejected_svg_skips_scene_not_run(self):
  import tempfile,story_visual_assets as sva
  t={'topic_label':'x','scenes':[{'id':'s1','narration':'Female pandas ovulate only once a year, in the spring.'}]}
  old=sva.svg_get
  sva.svg_get=lambda *a,**k:(_ for _ in ()).throw(ValueError('Unsupported external SVG content'))
  try:
   with tempfile.TemporaryDirectory() as d:out=sva.apply(t,d)
  finally:sva.svg_get=old
  self.assertEqual(out['visual_asset_selection'][0]['status'],'asset-rejected')
