import unittest, sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'engine'))
import lottie_check as lc


class AnimationFileChecks(unittest.TestCase):
    def test_svg_script_rejected(self):
        with self.assertRaises(ValueError):
            lc.safe_svg(b'<svg><script>bad</script></svg>')

    def test_svg_external_ref_rejected(self):
        with self.assertRaises(ValueError):
            lc.safe_svg(b'<svg><path d="M0 0" fill="url(#x)"/></svg>')

    def test_plain_svg_ok(self):
        self.assertIn('<svg', lc.safe_svg(b'<svg><path d="M0 0"/></svg>'))

    def test_lottie_external_asset_rejected(self):
        raw = json.dumps(dict(layers=[], fr=30, ip=0, op=30, assets=[{'p': 'x.png'}])).encode()
        with self.assertRaises(ValueError):
            lc.validate(raw, 'lottie')

    def test_lottie_expression_rejected(self):
        raw = json.dumps(dict(layers=[{'x': 'time*2'}], fr=30, ip=0, op=30)).encode()
        with self.assertRaises(ValueError):
            lc.validate(raw, 'lottie')

    def test_lottie_ok(self):
        lc.validate(json.dumps(dict(layers=[], fr=30, ip=0, op=30)).encode(), 'lottie')


class TimelineChecks(unittest.TestCase):
    def test_anchor_and_beats(self):
        import scene_timeline as st
        words = [dict(w='Ice', start=0, end=.4), dict(w='floats', start=.4, end=.9)]
        t = st.build_timeline(dict(duration_s=3.4, scenes=[dict(title='Ice floats', kind='hook', start_anchor='Ice floats')],
                                   word_times=words))
        self.assertEqual(t['motion_beats'][0]['cue'], 'hook_snap')
        self.assertEqual(t['scenes'][0]['end_s'], 3.4)

    def test_first_scene_must_start_at_zero(self):
        import scene_timeline as st
        with self.assertRaises(ValueError):
            st.build_timeline(dict(duration_s=4, scenes=[dict(id='a', at_s=1, title='x', kind='icon')]))

    def test_ambiguous_anchor_rejected(self):
        import scene_timeline as st
        words = [dict(w='a', start=0, end=.1), dict(w='a', start=.2, end=.3)]
        with self.assertRaises(ValueError):
            st.build_timeline(dict(duration_s=4, scenes=[dict(title='a', kind='icon', start_anchor='a')], word_times=words))


if __name__ == '__main__':
    unittest.main()
