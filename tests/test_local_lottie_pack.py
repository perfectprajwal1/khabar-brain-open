import json,sys,unittest,hashlib
from pathlib import Path
R=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(R/'scripts'))
from local_lottie_pack import apply,pick
from visual_coverage_gate import review
class PackTests(unittest.TestCase):
 def test_hashes_and_provenance(self):
  for a in json.loads((R/'assets/animated/pack.json').read_text())['assets']:
   self.assertEqual(hashlib.sha256((R/a['path']).read_bytes()).hexdigest(),a['sha256']);self.assertTrue((R/a['license_path']).exists());self.assertTrue(a['creator']);self.assertTrue(a['source_url'])
 def test_octopus_is_no_icon_not_planet(self):
  t=apply({'scenes':[{'id':'s1','kind':'icon','narration':'Two pump blood to the gills.'}]})
  self.assertTrue(t['scenes'][0]['no_icon']);self.assertFalse(t['icons']);self.assertTrue(review(t)['ok'])
 def test_clock_chooses_real_asset(self):
  t=apply({'scenes':[{'id':'s1','kind':'icon','narration':'Watch the clock.'}]})
  self.assertEqual(t['scenes'][0]['icon_key'],'ua-clock');self.assertIn('layers',t['icons']['ua-clock'])
 def test_phrase_order_required(self):
  self.assertIsNone(pick('drop in the water', [{'phrases':['water drop']}]))
