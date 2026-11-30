import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from accent_stickers import apply
class Accents(unittest.TestCase):
 def test_layer_preserves_text_and_stock(self):
  t={'scenes':[{'id':'s','narration':'Gas drifts and water washes it away.','fallback_text':'Exact words','stock_video':{'src':'real.mp4'}}]}
  r=apply(t);s=r['scenes'][0];self.assertIn('ua-droplet',s['accent_icons']);self.assertIn('ua-wind',s['accent_icons']);self.assertEqual(s['fallback_text'],'Exact words');self.assertEqual(s['stock_video']['src'],'real.mp4')
 def test_hook_untouched_and_no_random_icon(self):
  t={'scenes':[{'id':'a','narration':'Why cry?','typography':{'text':'Why cry?'}},{'id':'b','narration':'Some unmatched phrase.'}]};r=apply(t)
  self.assertNotIn('accent_icons',r['scenes'][0]);self.assertEqual(r['scenes'][1]['accent_icons'],[])
