import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
from visual_events import plan_events
class EventsTest(unittest.TestCase):
 def test_cadence(self):
  r=plan_events([dict(start=0,end=10,line=1,w='Ice')],10)
  ts=[e['time'] for e in r['events']]
  self.assertEqual(ts[0],0)
  self.assertTrue(all(1.5<=b-a<=2 for a,b in zip(ts,ts[1:])))
  self.assertLessEqual(10-ts[-1],2)
 def test_bad_cadence(self):
  with self.assertRaises(ValueError):plan_events([],3,1)
 def test_no_external_skill_execution(self):
  source=(Path(__file__).resolve().parent.parent/'scripts/brain.py').read_text()
  self.assertIn("sk('reel-direction')",source)
  self.assertNotIn("sk('vendor/",source)
