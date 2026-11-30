import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from scene_design_audit import audit
class SceneAudit(unittest.TestCase):
 def base(self):return dict(duration_s=12,fps=30,scenes=[dict(id='a',at_s=0,end_s=3,typography={'text':'Why?'},narration='Why?'),dict(id='b',at_s=3,end_s=12,icon_key='search',narration='It releases enzymes because you cut it.')])
 def test_complete_and_mechanism_warning(self):
  r=audit(self.base());self.assertTrue(r['ok']);self.assertTrue(any('mechanism' in x['reason'] for x in r['warnings']))
 def test_gap_overlap_and_missing_duration(self):
  for val in (2,4):
   t=self.base();t['scenes'][1]['at_s']=val;self.assertFalse(audit(t)['ok'])
  t=self.base();t['scenes'][-1]['end_s']=11;self.assertFalse(audit(t)['ok'])
 def test_no_scenes(self):self.assertFalse(audit(dict(duration_s=3))['ok'])
 def test_missing_assets_is_warning(self):
  t=self.base();t['scenes'][1].pop('icon_key');self.assertTrue(audit(t)['ok']);self.assertTrue(any('asset' in w['reason'] for w in audit(t)['warnings']))
