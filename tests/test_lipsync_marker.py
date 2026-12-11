"""A finished Kaggle session is only reused when the same voice AND the same kernel
template made it.

The voice-only marker was a trap: after the silence-pad change the template differs but
the voice does not, so the reuse path downloaded the old render, skipped the push, and
the fix would have looked like it did nothing.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

import kaggle_lipsync  # noqa: E402


class SourceMarker(unittest.TestCase):
    def setUp(self):
        self.audio = ROOT / 'kaggle' / 'lipsync_template.py'   # any two stable files will do
        self.tpl = ROOT / 'scripts' / 'kaggle_lipsync.py'

    def test_marker_is_voice_and_template(self):
        m = kaggle_lipsync.source_marker(self.audio, self.tpl)
        self.assertEqual(len(m.split(':')), 2)
        self.assertEqual(kaggle_lipsync.source_marker(self.audio, self.tpl), m)

    def test_old_voice_only_marker_is_stale(self):
        # what every session written before this change looks like
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            (out / 'lipsync-source.txt').write_text('a' * 64)
            self.assertTrue(kaggle_lipsync.stale(out, kaggle_lipsync.source_marker(self.audio, self.tpl)))

    def test_missing_marker_is_stale(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            self.assertTrue(kaggle_lipsync.stale(Path(td), 'x:y'))

    def test_current_marker_is_not_stale(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            m = kaggle_lipsync.source_marker(self.audio, self.tpl)
            (out / 'lipsync-source.txt').write_text(m + '\n')
            self.assertFalse(kaggle_lipsync.stale(out, m))


if __name__ == '__main__':
    unittest.main()
