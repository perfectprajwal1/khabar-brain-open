import hashlib, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import kaggle_lipsync as k


class SourceMarkerTests(unittest.TestCase):
    def test_kernel_code_embeds_voice_sha(self):
        with tempfile.TemporaryDirectory() as d:
            photo = Path(d) / 'p.jpg'; photo.write_bytes(b'\xff\xd8photo')
            audio = Path(d) / 'v.mp3'; audio.write_bytes(b'voicebytes')
            sha = hashlib.sha256(b'voicebytes').hexdigest()
            code = k.kernel_code('x @@PHOTO@@ y @@AUDIO@@ z @@AUDIOSHA@@', photo, audio, sha)
            assert sha in code and '@@AUDIOSHA@@' not in code

    def test_stale_detection(self):
        with tempfile.TemporaryDirectory() as d:
            # no marker (pre-marker session): stale
            assert k.stale(d, 'abc')
            # matching marker: fresh
            Path(d, 'lipsync-source.txt').write_text('abc')
            assert not k.stale(d, 'abc')
            # different marker (older voice): stale
            Path(d, 'lipsync-source.txt').write_text('def')
            assert k.stale(d, 'abc')
