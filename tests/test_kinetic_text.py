import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'engine'))
from scene_timeline import build_timeline
class Kinetic(unittest.TestCase):
 def data(self,spec):return dict(duration_s=4,scenes=[dict(id='s',at_s=0,kind='hook',title='TEST',typography=spec)])
 def test_effects_preserved(self):
  for effect in ['pop','scale','slide','dance']:
   spec=dict(lines=['ONE EVENT'],effect=effect)
   self.assertEqual(build_timeline(self.data(spec))['scenes'][0]['typography'],spec)
 def test_fail_closed(self):
  for spec in [dict(lines=['hello'],effect='bounce'),dict(lines=['x'*25],effect='pop'),dict(lines=['one two three four five six seven eight nine'],effect='slide'),dict(lines=['OK'],effect='scale',accent_line=4),dict(lines=[],effect='pop')]:
   with self.assertRaises(ValueError):build_timeline(self.data(spec))
 def test_onsets(self):
  valid=dict(lines=['ONE EVENT'],effect='dance',word_at_s=[.2,.4])
  self.assertEqual(build_timeline(self.data(valid))['scenes'][0]['typography'],valid)
  for onsets in [[.4,.2],[-1,.2],[.2],[.2,8]]:
   with self.assertRaises(ValueError):build_timeline(self.data(dict(valid,word_at_s=onsets)))
 def test_auto_select_and_protect(self):
  from auto_typography import apply_auto_text
  d=dict(auto_text=True,duration_s=6,word_times=[dict(text='Hello',start_s=.2),dict(text='world',start_s=.5),dict(text='One',start_s=2.2),dict(text='event',start_s=2.5)],scenes=[dict(id='h',at_s=0,title='HELLO WORLD',narration='Hello world'),dict(id='s',at_s=2,title='ONE EVENT',narration='But one event'),dict(id='f',at_s=4,title='5 MILES',narration='5 miles')])
  out=apply_auto_text(d)
  self.assertEqual([x['selected'] for x in out['auto_text_selection']],[True,True,False])
  self.assertEqual(out['scenes'][0]['typography']['word_at_s'],[.2,.5])
 def test_auto_off(self):
  from auto_typography import apply_auto_text
  d=dict(scenes=[]);self.assertIs(apply_auto_text(d),d);self.assertNotIn('auto_text_selection',d)
if __name__=='__main__':unittest.main()
