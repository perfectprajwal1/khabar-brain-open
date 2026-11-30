import sys,unittest
from pathlib import Path
R=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(R/'scripts'))
from encoded_audio_qc import assess
class AudioQC(unittest.TestCase):
 def test_encoded_peak_failure(self):self.assertFalse(assess('Summary:\n I: -17.9 LUFS\n Peak: 0.7 dBFS')['ok'])
 def test_pass(self):self.assertTrue(assess('Summary:\n I: -18.2 LUFS\n Peak: -2.3 dBFS')['ok'])
 def test_missing(self):self.assertFalse(assess('no stats')['ok'])
 def test_no_seven_word_truncation(self):
  self.assertNotIn("split()[:7]",(R/'scripts/new_story_top_prepare.py').read_text())
