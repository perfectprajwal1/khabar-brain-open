import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
from topic_gate import choose_ranked,check_candidate,TopicLimitStop
class Gate(unittest.TestCase):
 def test_next_and_bound(self):
  facts={x:dict(id=x) for x in 'abcd'};log=[]
  selected=choose_ranked([(1,x) for x in facts],facts,lambda f:dict(ok=f['id']=='b',reasons=['blocked']),log)
  self.assertEqual(selected,'b');self.assertEqual(len(log),2)
  log=[];self.assertIsNone(choose_ranked([(1,x) for x in facts],facts,lambda f:dict(ok=False),log));self.assertEqual(len(log),3)
 def test_unknown_stops(self):
  def fail(url):raise TimeoutError()
  fact=dict(topic='x',claims=[dict(id='c',text='A fact',sources=[dict(url='https://example.test')])])
  with self.assertRaises(TopicLimitStop):check_candidate(fact,fail)
 def test_conflict_no_fetch(self):
  f=dict(claims=[dict(id='c',text='300 bones',sources=[dict(quotes=['300']),dict(quotes=['275 to 300'])])])
  self.assertFalse(check_candidate(f,lambda u:self.fail('fetch'))['ok'])
if __name__=='__main__':unittest.main()
