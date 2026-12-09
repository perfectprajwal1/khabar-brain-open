import sys,os,unittest
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','scripts'))
from make_caption import topic_tags
class T(unittest.TestCase):
    def test_no_filler_tags(self):
        t=topic_tags('It is possible that the ring could be debris from the impact of a very small moon')
        self.assertNotIn('#possible',t);self.assertNotIn('#could',t)
        self.assertIn('#ring',t);self.assertIn('#debris',t)
if __name__=='__main__':unittest.main()
