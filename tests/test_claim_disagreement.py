import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
from claim_disagreement import disagreements
class Disagreement(unittest.TestCase):
 def test_range_endpoint(self):
  c=dict(id='c1',text='About 300 bones',sources=[dict(quotes=['about 300 bones']),dict(quotes=['275 to 300 bones'])])
  self.assertTrue(disagreements([c]))
 def test_equal(self):
  c=dict(text='206 bones',sources=[dict(quotes=['adults have 206 bones']),dict(quotes=['206 bones in adults'])])
  self.assertFalse(disagreements([c]))
if __name__=='__main__':unittest.main()
