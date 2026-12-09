import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from offline_visual_fallback import apply
class OfflineFallback(unittest.TestCase):
 def test_empty_gets_exact_text(self):
  t=apply({'scenes':[{'id':'s','narration':'Exact complete science sentence.','no_icon':True}]})
  self.assertEqual(t['scenes'][0]['fallback_text'],'Exact complete science sentence.');self.assertNotIn('no_icon',t['scenes'][0])
 def test_literal_and_typography_kept(self):
  t=apply({'scenes':[{'id':'a','typography':{'text':'Why?'}},{'id':'b','sticker':{'sprite':'real.png'},'no_icon':True}]})
  self.assertNotIn('fallback_text',t['scenes'][0]);self.assertNotIn('fallback_text',t['scenes'][1]);self.assertNotIn('no_icon',t['scenes'][1])
 def test_unexplained_svg_replaced(self):
  t=apply({'scenes':[{'id':'c','asset_source':'bioicons','svg_markup':'<svg/>','narration':'Unchanged chemistry.'}]})
  self.assertNotIn('svg_markup',t['scenes'][0]);self.assertEqual(t['scenes'][0]['fallback_text'],'Unchanged chemistry.')

class NoDoubledSentence(unittest.TestCase):
 def test_spoken_line_is_never_printed_twice(self):
  # run 48418238855: every body card showed the same sentence as headline and again in the box
  line='Spreading rate is the rate at which an ocean basin widens due to seafloor spreading.'
  t=apply({'scenes':[{'id':'d','title':line,'detail':'','narration':line}]})
  self.assertNotIn('fallback_text',t['scenes'][0]);self.assertIs(t['scenes'][0].get('no_icon'),True)
 def test_a_different_exact_text_card_is_kept(self):
  t=apply({'scenes':[{'id':'e','title':'A short headline.','narration':'A different complete sentence.'}]})
  self.assertEqual(t['scenes'][0]['fallback_text'],'A different complete sentence.')
