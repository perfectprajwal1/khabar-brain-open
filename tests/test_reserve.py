import sys,json,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
import build_reserve

FACT=lambda i,t,c: {'id':i,'topic':t,'claim':c,'discovered':True}

class Fresh(unittest.TestCase):
 def test_new_fact_is_fresh(self):
  self.assertTrue(build_reserve.fresh(FACT('a','Octopuses have three hearts','An octopus has three hearts.'),set(),[]))
 def test_known_id_rejected(self):
  self.assertFalse(build_reserve.fresh(FACT('a','Octopuses have three hearts','x'),{'a'},[]))
 def test_similar_topic_rejected(self):
  self.assertFalse(build_reserve.fresh(FACT('b','Octopus hearts and copper blood','The octopus has three hearts and blue blood.'),set(),['Octopuses have three hearts']))
 def test_different_topic_fresh(self):
  self.assertTrue(build_reserve.fresh(FACT('b','Moon dust smells like gunpowder','Astronauts said lunar dust smells like gunpowder.'),set(),['Octopuses have three hearts']))

class Refill(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); root=Path(self.tmp.name)
  build_reserve.RESERVE=root/'reserve.json'; build_reserve.PACK=root/'pack.json'; build_reserve.HIST=root/'hist.json'
  build_reserve.PACK.write_text(json.dumps({'facts':[FACT('in-pack','Saturn rings are young','The rings of Saturn may be young.')]}))
  build_reserve.HIST.write_text(json.dumps({'completed_preview_topics':['used-one'],'gate_blocked_topics':['blocked-topic']}))
  self.root=root
 def tearDown(self):self.tmp.cleanup()
 def test_refill_adds_and_keeps(self):
  cands=[[FACT('used-one','Whatever topic here','x'),FACT('new-one','Venus spins backwards slowly','Venus rotates in the opposite direction.')]]
  added=build_reserve.refill(self.root,target=2,rounds=1,discover=lambda *a,**k:cands.pop(0), write_check=lambda f: [])
  self.assertEqual(added,['new-one'])
  res=json.loads(build_reserve.RESERVE.read_text())
  self.assertEqual([f['id'] for f in res['facts']],['new-one'])
 def test_refill_drops_used_and_blocked(self):
  build_reserve.RESERVE.write_text(json.dumps({'facts':[FACT('used-one','A used story','x'),FACT('keep-one','Sharks are older than trees','Sharks predate trees.'),FACT('blk','A blocked topic story','blocked topic claim words')]}))
  build_reserve.refill(self.root,target=5,rounds=1,discover=lambda *a,**k:[], write_check=lambda f: [])
  res=json.loads(build_reserve.RESERVE.read_text())
  self.assertEqual([f['id'] for f in res['facts']],['keep-one'])
 def test_refill_stops_at_target(self):
  topics=[('Octopuses have three hearts','An octopus has three hearts.'),('Venus spins backwards slowly','Venus rotates in the opposite direction.'),('Moon dust smells like gunpowder','Lunar dust smells like gunpowder.'),('Sharks are older than trees','Sharks predate trees.'),('Wombats make cube droppings','Wombat droppings are cube shaped.')]
  cands=[[FACT('n%d'%i,t,c) for i,(t,c) in enumerate(topics)]]
  added=build_reserve.refill(self.root,target=2,rounds=1,discover=lambda *a,**k:cands.pop(0), write_check=lambda f: [])
  self.assertEqual(len(added),2)

if __name__=='__main__':unittest.main()
