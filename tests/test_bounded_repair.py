import unittest,sys,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
import bounded_repair as r
class Repair(unittest.TestCase):
 def setUp(self):r.CALLS=0
 def test_error_feedback_then_pass(self):
  prompts=[]
  def request(p):prompts.append(p);return (0 if len(prompts)==1 else 1),{}
  v,_=r.generate('test','prompt',request,lambda v:['exact gate reason'] if not v else [])
  self.assertEqual(v,1);self.assertIn('exact gate reason',prompts[1])
 def test_limit(self):
  with self.assertRaises(r.StageRejected):r.generate('test','p',lambda p:(0,{}),lambda v:['bad'])
  self.assertEqual(r.CALLS,4)
 def test_provider_never_retried(self):
  def fail(p):raise RuntimeError('provider refusal')
  with self.assertRaises(RuntimeError):r.generate('test','p',fail,lambda v:[])
  self.assertEqual(r.CALLS,1)
 def test_shape_error_repair(self):
  seen=[]
  def request(p):seen.append(p);return ({} if len(seen)==1 else {'lines':[]}),{}
  v,_=r.generate('shape','p',request,lambda v:[],lambda v:v['lines'])
  self.assertEqual(v,[]);self.assertEqual(len(seen),2)
 def test_global_budget(self):
  r.CALLS=12
  with self.assertRaises(r.StageRejected):r.generate('t','p',lambda p:(1,{}),lambda v:[])
