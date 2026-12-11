import hashlib, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import kaggle_lipsync as k


class PushPlanTests(unittest.TestCase):
    def test_a_running_session_never_gets_a_second_job(self):
        assert k.plan('QUEUED') == 'wait'
        assert k.plan('RUNNING') == 'wait'

    def test_a_completed_session_is_reused_before_a_new_gpu_job(self):
        # a failure after the collect (join, compose, a gate) must not cost a fresh session
        assert k.plan('COMPLETE') == 'reuse'

    def test_a_dead_session_pushes(self):
        assert k.plan('ERROR') == 'push'
        assert k.plan('CANCEL') == 'push'
        assert k.plan('NONE') == 'push'

    def test_an_unreadable_status_stops(self):
        assert k.plan('UNKNOWN:401 Client Error') == 'stop'

    def test_a_forced_collect_poll_stays_green_while_running(self):
        assert k.pending_ok(True, 'RUNNING')
        assert k.pending_ok(True, 'QUEUED')
        # a plain collect of a running session keeps its own message and does not use the poll path
        assert not k.pending_ok(False, 'RUNNING')
        # a finished session with no output is a real failure, never a pending poll
        assert not k.pending_ok(True, 'COMPLETE')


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


if __name__ == '__main__':
    unittest.main()
