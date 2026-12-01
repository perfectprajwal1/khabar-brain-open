import sys, unittest, copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'engine'))
from auto_typography import apply_auto_text

class KineticAdapterTests(unittest.TestCase):
 def fixture(self, intent='text'):
  return dict(auto_text=True,duration_s=2,scenes=[dict(id='s0',at_s=0,end_s=1,kind='icon',title='Three hearts',narration='Three hearts',visual_intent={'kind':intent},claim_ids=['c1']),dict(id='s1',at_s=1,end_s=2,kind='icon',title='Comment below',narration='Comment below',visual_intent={'kind':'text'})],word_times=[dict(text='Three',start_s=0),dict(text='hearts',start_s=.5),dict(text='Comment',start_s=1),dict(text='below',start_s=1.8)])
 def test_factual_text_gets_fullscreen_without_rewriting(self):
  t=apply_auto_text(self.fixture());s=t['scenes'][0]
  self.assertEqual(s['typography']['effect'],'dance');self.assertEqual(s['claim_ids'],['c1']);self.assertEqual(s['narration'],'Three hearts');self.assertEqual(s['typography']['word_at_s'][0],0)
 def test_true_source_visual_still_protected(self):
  t=apply_auto_text(self.fixture('source'));self.assertNotIn('typography',t['scenes'][0])
 def test_final_hold_extends_not_speeds_audio(self):
  t=apply_auto_text(self.fixture());self.assertEqual(t['duration_s'],2.35);self.assertEqual(t['scenes'][-1]['typography']['word_at_s'],[0, .8])
 def test_digit_metric_stays_protected(self):
  t=self.fixture();t['scenes'][0].update(title='3 hearts',narration='3 hearts',kind='metric');t=apply_auto_text(t);self.assertNotIn('typography',t['scenes'][0])

class LongHookTests(unittest.TestCase):
 def test_long_spoken_hook_still_pops(self):
  # pk 2026-12-01 ('I need opening same as volcano'): a long hook keeps the word-by-word
  # full-bleed opening; the renderer shrinks the type beyond 5 lines.
  title='1,500. From 1,500 to 2,500 earthquakes typically occur each year within Yellowstone. How about that?'
  words=[];onset=0.0
  for w in title.split():
   words.append(dict(text=w,start_s=round(onset,2)));onset+=0.5
  tl=dict(auto_text=True,duration_s=10,scenes=[dict(id='s0',at_s=0,end_s=9.5,kind='icon',title=title,narration=title,visual_intent={'kind':'text'},claim_ids=['c1']),dict(id='s1',at_s=9.5,end_s=10,kind='icon',title='Next',narration='Next',visual_intent={'kind':'text'})],word_times=words)
  out=apply_auto_text(tl);typ=out['scenes'][0].get('typography')
  self.assertIsNotNone(typ);self.assertEqual(typ['effect'],'dance');self.assertLessEqual(len(typ['lines']),7)
