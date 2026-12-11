"""The lip-sync pad/trim fix: one second of silence in, one second cut back off.

Before this fix the SoulX render ramped over its first second (head arrives at a
different size and slides into place), so a reel joined from it opened on a visible
jump. The pad moves that ramp into silence and the trim removes it.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

import lipsync_pad  # noqa: E402


def duration(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                          '-of', 'csv=p=0', str(path)], capture_output=True, text=True)
    return float(out.stdout.strip())


@unittest.skipIf(not shutil.which('ffmpeg'), 'ffmpeg not installed')
class PadTrim(unittest.TestCase):
    def test_pad_adds_exactly_the_pad_length(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / 'voice.wav'
            out = Path(td) / 'voice_pad.wav'
            subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-t', '2.0',
                            '-i', 'sine=frequency=440:sample_rate=16000', '-ac', '1', str(src)],
                           check=True, capture_output=True)
            lipsync_pad.pad(src, out)
            self.assertAlmostEqual(duration(out), 3.0, delta=0.08)

    def test_trim_removes_exactly_the_pad_length(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / 'render.mp4'
            out = Path(td) / 'lipsync.mp4'
            subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-t', '3.0',
                            '-i', 'testsrc=size=108x192:rate=25', '-pix_fmt', 'yuv420p', str(src)],
                           check=True, capture_output=True)
            lipsync_pad.trim(src, out)
            self.assertAlmostEqual(duration(out), 2.0, delta=0.15)

    def test_trim_offset_is_the_pad_offset(self):
        # a copy that drifts apart from the pad would leave part of the ramp in the reel
        pad_s = '%.3f' % lipsync_pad.PAD_S
        self.assertIn(pad_s, lipsync_pad.trim_args('a.mp4', 'b.mp4'))
        self.assertIn(pad_s, lipsync_pad.pad_args('a.wav', 'b.wav'))


class KernelTemplate(unittest.TestCase):
    """The Kaggle kernel cannot import scripts/, so the template carries its own copy.
    These hold that copy to the fix: padded audio in, trim off, whisper on the original."""

    def setUp(self):
        self.tpl = (ROOT / 'kaggle' / 'lipsync_template.py').read_text()

    def test_pad_length_matches_the_shared_constant(self):
        self.assertIn('PAD_S = %.1f' % lipsync_pad.PAD_S, self.tpl)

    def test_model_is_fed_the_padded_audio(self):
        self.assertIn('--audio_path ' + "' + W + '/voice16k_pad.wav", self.tpl)
        self.assertNotIn('--audio_path ' + "' + W + '/voice16k.wav", self.tpl)

    def test_model_writes_the_padded_render_and_the_trim_writes_lipsync_mp4(self):
        self.assertIn('--save_file ' + "' + W + '/lipsync_pad.mp4", self.tpl)
        self.assertIn("-ss %.3f -i ' % PAD_S", self.tpl)
        self.assertIn("'/lipsync_pad.mp4 -c:v libx264", self.tpl)
        self.assertIn("'/lipsync.mp4'", self.tpl)

    def test_whisper_transcribes_the_original_audio(self):
        # word timings are used against the trimmed render; padded audio would shift them
        self.assertIn("_m.transcribe(W + '/voice16k.wav'", self.tpl)
        self.assertNotIn("_m.transcribe(W + '/voice16k_pad.wav'", self.tpl)


if __name__ == '__main__':
    unittest.main()
