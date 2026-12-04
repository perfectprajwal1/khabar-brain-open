"""trim_voice_lead: a late first word (loud breath/noise lead-in) is cut back
so the hook pops inside the 1 s gate; normal voices are untouched; word times
stay in sync with the audio."""
import json, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import trim_voice_lead

TMP = Path('/tmp/trim-voice-lead-test')


def synth(path, segments):
    ins, concat = [], ''
    for i, (kind, dur) in enumerate(segments):
        src = 'sine=frequency=880:duration=%.2f' % dur if kind == 'tone' else 'anullsrc=r=44100:cl=mono:d=%.2f' % dur
        ins += ['-f', 'lavfi', '-i', src]
        concat += '[%d:a]' % i
    subprocess.run(['ffmpeg', '-y', '-v', 'error', *ins, '-filter_complex',
                    concat + 'concat=n=%d:v=0:a=1[out]' % len(segments), '-map', '[out]', '-c:a', 'pcm_s16le', str(path)],
                   check=True, capture_output=True)


def words(starts):
    out, t = [], 0.0
    for i, s in enumerate(starts):
        out.append({'w': 'w%d' % i, 'text': 'w%d' % i, 'start': s, 'end': s + 0.3, 'line': 1})
    return out


class TrimVoiceLead(unittest.TestCase):
    def setUp(self):
        TMP.mkdir(exist_ok=True)
        for f in TMP.iterdir():
            f.unlink()

    def make_dir(self, lead, first_word):
        synth(TMP / 'voice.wav', [('silence', lead), ('tone', 3.0)])
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(TMP / 'voice.wav'), '-ar', '44100', '-b:a', '128k',
                        str(TMP / 'voice.mp3')], check=True, capture_output=True)
        (TMP / 'words_aligned.json').write_text(json.dumps(words([first_word, first_word + 1.0, first_word + 2.0])))

    def test_loud_lead_trimmed_and_words_shifted(self):
        # Lumbini 2026-12-04: first word at 1.18 s behind a loud breath.
        self.make_dir(1.2, 1.18)
        trim_voice_lead.main(str(TMP))
        rep = json.loads((TMP / 'voice_lead_trim.json').read_text())
        self.assertAlmostEqual(rep['offset_s'], 1.03, places=2)
        w = json.loads((TMP / 'words_aligned.json').read_text())
        self.assertAlmostEqual(w[0]['start'], 0.15, places=2)   # inside the 1 s gate
        self.assertAlmostEqual(w[1]['start'], 1.15, places=2)   # spacing preserved
        self.assertLess(trim_voice_lead.duration(TMP / 'voice.wav'), 3.3)
        self.assertGreater(trim_voice_lead.duration(TMP / 'voice.wav'), 2.9)

    def test_normal_voice_untouched(self):
        self.make_dir(0.3, 0.3)
        before = trim_voice_lead.duration(TMP / 'voice.wav')
        trim_voice_lead.main(str(TMP))
        rep = json.loads((TMP / 'voice_lead_trim.json').read_text())
        self.assertEqual(rep['offset_s'], 0.0)
        self.assertAlmostEqual(trim_voice_lead.duration(TMP / 'voice.wav'), before, delta=0.05)
        w = json.loads((TMP / 'words_aligned.json').read_text())
        self.assertEqual(w[0]['start'], 0.3)

    def test_beyond_sanity_no_cut(self):
        self.make_dir(4.0, 4.2)
        trim_voice_lead.main(str(TMP))
        rep = json.loads((TMP / 'voice_lead_trim.json').read_text())
        self.assertEqual(rep['offset_s'], 0.0)
        self.assertGreater(trim_voice_lead.duration(TMP / 'voice.wav'), 6.5)


if __name__ == '__main__':
    unittest.main()
