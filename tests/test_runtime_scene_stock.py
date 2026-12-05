import shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
from runtime_scene_stock import chroma_screen, clip_relevant, content_words

def clip(path, color):
    subprocess.run(['ffmpeg', '-nostats', '-v', 'error', '-f', 'lavfi', '-i',
                    'color=c=%s:s=320x180:d=4' % color, '-pix_fmt', 'yuv420p', str(path)], check=True)

@unittest.skipUnless(shutil.which('ffmpeg'), 'ffmpeg required')
class ChromaScreenTests(unittest.TestCase):
    def test_green_screen_clip_rejected(self):
        # Real kumari-reel defect 2026-12-02: a flag clip shot on green screen reached a live card.
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'green.mp4'; clip(p, '0x00B140')
            self.assertTrue(chroma_screen(p))
    def test_pure_green_clip_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'pure.mp4'; clip(p, '0x00FF00')
            self.assertTrue(chroma_screen(p))
    def test_blue_screen_not_flagged_by_design(self):
        # Blue chroma is deliberately not rejected: the band would also catch saturated sky.
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'blue.mp4'; clip(p, '0x0047AB')
            self.assertFalse(chroma_screen(p))
    def test_forest_green_not_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'forest.mp4'; clip(p, '0x2D5016')
            self.assertFalse(chroma_screen(p))
    def test_sky_blue_not_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'sky.mp4'; clip(p, '0x87A5C8')
            self.assertFalse(chroma_screen(p))
    def test_dark_clip_not_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'dark.mp4'; clip(p, '0x1a1a2e')
            self.assertFalse(chroma_screen(p))

if __name__ == '__main__':
    unittest.main()


class ClipRelevanceTests(unittest.TestCase):
    def test_speaker_membrane_clip_rejected_for_diatom_scene(self):
        # live run 47518050402: hi-fi speaker cone matched a diatom scene on 'membrane' alone
        words = content_words('from the membrane bound vesicle in diatoms has been hypothesized')
        assert not clip_relevant(words, 'loudspeaker, sound, volume, music, membrane, loudness, speaker, stereo, hifi')

    def test_two_shared_words_accept(self):
        words = content_words('silica deposition inside the diatom shell')
        assert clip_relevant(words, 'diatom, microscope, silica, algae, plankton')

    def test_single_word_in_first_three_tags_accepts(self):
        words = content_words('silica deposition inside the diatom shell')
        assert clip_relevant(words, 'diatom, algae, plankton, microscope')

    def test_no_shared_word_rejected(self):
        words = content_words('silica uptake and deposition')
        assert not clip_relevant(words, 'palace, drone, view, place, landscape')

    def test_empty_tags_rejected(self):
        assert not clip_relevant(content_words('diatom shell'), '')
