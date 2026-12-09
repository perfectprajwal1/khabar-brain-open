"""Voice cleanup chain: the lead-in is cut so the first word pops inside the
1 s hook gate, middle silences still shrink, speech is never eaten."""
import subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
from voice_filters import LEAD_TRIM, MIDDLE_TRIM, VOICE_CLEAN

TMP = Path('/tmp/voice-filter-test')


def run(args):
    subprocess.run(args, check=True, capture_output=True)


def synth(path, segments):
    """Build a wav by concatenating tone/silence segments (44.1k mono)."""
    ins, fc, concat = [], [], ''
    for i, (kind, dur) in enumerate(segments):
        src = 'sine=frequency=880:duration=%.2f' % dur if kind == 'tone' else 'anullsrc=r=44100:cl=mono:d=%.2f' % dur
        ins += ['-f', 'lavfi', '-i', src]
        fc += '[%d:a]' % i
        concat += '[%d:a]' % i
    fc = concat + 'concat=n=%d:v=0:a=1[out]' % len(segments)
    run(['ffmpeg', '-y', '-v', 'error', *ins, '-filter_complex', fc, '-map', '[out]', '-c:a', 'pcm_s16le', str(path)])


def duration(path):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)]).decode())


def head_rms_db(path, seconds=0.2):
    out = subprocess.run(['ffmpeg', '-hide_banner', '-t', '%.2f' % seconds, '-i', str(path), '-af', 'volumedetect', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    for line in out.splitlines():
        if 'mean_volume' in line:
            return float(line.split('mean_volume:')[1].strip().rstrip(' dB'))
    raise AssertionError('no mean_volume in ' + out[-400:])


class VoiceFilters(unittest.TestCase):
    def setUp(self):
        TMP.mkdir(exist_ok=True)

    def clean(self, name, segments):
        src, dst = TMP / (name + '.wav'), TMP / (name + '-clean.wav')
        synth(src, segments)
        run(['ffmpeg', '-y', '-v', 'error', '-i', str(src), '-af', VOICE_CLEAN, str(dst)])
        return src, dst

    def test_lead_silence_cut_hook_pops(self):
        # Lumbini 2026-12-04: ~1.2 s soft lead-in pushed the first word to 1.18 s.
        src, dst = self.clean('lead', [('silence', 1.2), ('tone', 2.5)])
        self.assertLess(duration(dst), duration(src) - 1.0)
        self.assertGreater(head_rms_db(dst), -30.0)  # first 0.2 s is already speech-loud

    def test_no_lead_no_cut(self):
        src, dst = self.clean('nolead', [('tone', 3.0)])
        self.assertAlmostEqual(duration(dst), duration(src), delta=0.15)

    def test_middle_silence_still_shrinks(self):
        src, dst = self.clean('middle', [('tone', 1.5), ('silence', 1.5), ('tone', 1.5)])
        # long pauses shrink to a natural ~0.3 s sentence pause (not squeezed to 0.12 s)
        self.assertLess(duration(dst), duration(src) - 0.8)
        self.assertGreater(duration(dst), 2.5)  # the tone is never eaten

    def test_short_pause_survives(self):
        src, dst = self.clean('breath', [('tone', 1.0), ('silence', 0.2), ('tone', 1.0)])
        self.assertAlmostEqual(duration(dst), duration(src), delta=0.2)


if __name__ == '__main__':
    unittest.main()
