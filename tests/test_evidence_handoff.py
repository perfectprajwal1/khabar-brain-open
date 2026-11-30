import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
from discovery_handoff import handoff
from evidence_gate import evaluate
class Evidence(unittest.TestCase):
 def test_lead_cannot_render(self):
  d=handoff(dict(candidates=[dict(title='A headline',url='https://nasa.gov/x',publisher='NASA')]))
  self.assertFalse(d['voice_allowed']);self.assertFalse(d['render_allowed']);self.assertEqual(d['candidates'][0]['status'],'blocked')
 def test_conflicting_claim_blocked(self):
  f=dict(topic='bones',claims=[dict(id='c',text='300 bones',sources=[dict(org='A',url='https://nasa.gov/a',quotes=['about 300 bones']),dict(org='B',url='https://esa.int/b',quotes=['275 to 300 bones'])])])
  d=evaluate(f,lambda u:self.fail('fetch'))
  self.assertEqual(d['status'],'blocked');self.assertEqual(d['claims'][0]['semantic_status'],'unreviewed')
if __name__=='__main__':unittest.main()
