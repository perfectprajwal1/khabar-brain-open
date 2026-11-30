import unittest,tempfile,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
from request_checkpoint import Checkpoints,UnknownOutcome
class Requests(unittest.TestCase):
 def test_completed_reuses(self):
  with tempfile.TemporaryDirectory() as d:
   c=Checkpoints(d);self.assertEqual(c.run('x',lambda:'result'),'result');self.assertEqual(c.run('x',lambda:self.fail('replayed')),'result')
 def test_unknown_blocks(self):
  with tempfile.TemporaryDirectory() as d:
   c=Checkpoints(d)
   def fail():raise TimeoutError()
   with self.assertRaises(TimeoutError):c.run('x',fail)
   with self.assertRaises(UnknownOutcome):c.run('x',lambda:self.fail('replayed'))
if __name__=='__main__':unittest.main()
