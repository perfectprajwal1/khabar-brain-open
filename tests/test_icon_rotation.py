import sys,json,unittest,hashlib
from pathlib import Path
R=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(R/'scripts'))
from icon_candidates import candidates
from local_lottie_pack import apply
class Rotation(unittest.TestCase):
 def test_four_option_cap_rotation(self):
  es=[{'id':'ua-'+str(i),'phrases':['heart']} for i in range(6)]
  self.assertEqual(len(candidates('heart',es)),4);self.assertNotIn('ua-0',[x['id'] for x in candidates('heart',es,'ua-0')])
 def test_alias_and_negation(self):
  es=[{'id':'ua-heart','phrases':['heart']}];self.assertTrue(candidates('three hearts',es));self.assertFalse(candidates('no hearts',es))
 def test_full_pack_hashes(self):
  es=json.loads((R/'assets/animated/useanimations-all/manifest.json').read_text())['assets'];self.assertEqual(len(es),298)
  for x in es:self.assertEqual(hashlib.sha256((R/x['path']).read_bytes()).hexdigest(),x['sha256'])
 def test_used_topic_history(self):
  h=json.loads((R/'assets/facts/used_history.json').read_text());self.assertIn('octopus',h['completed_preview_topics'])
