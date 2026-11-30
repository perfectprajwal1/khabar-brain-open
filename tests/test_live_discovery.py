import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
from live_topic_discovery import allowed,parse_feed,rank
class Discovery(unittest.TestCase):
 def test_hosts(self):
  self.assertTrue(allowed('https://science.nasa.gov/feed/','nasa.gov'))
  for u in ['http://nasa.gov/','https://nasa.gov.bad.test/','https://user@nasa.gov/']:
   self.assertFalse(allowed(u,'nasa.gov'))
 def test_feed_is_data(self):
  raw=b'<rss><channel><item><title>How a moon works</title><link>https://science.nasa.gov/moon/</link></item><item><title>Other</title><link>https://bad.test/</link></item></channel></rss>'
  items=parse_feed(raw,'NASA','nasa.gov');self.assertEqual(len(items),1);self.assertIn('UNVERIFIED',items[0]['claim_status'])
 def test_rank_used(self):
  d=dict(title='How a moon works',url='https://nasa.gov/x');self.assertFalse(rank([d],[d['url']]))
if __name__=='__main__':unittest.main()
