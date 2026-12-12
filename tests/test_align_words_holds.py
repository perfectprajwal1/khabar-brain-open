"""No caption may hold one word past the freeze threshold.

render-checks refused the Venus reel (top run 48875049785) with "freeze: frozen stretch starting at 19.9667". The
cause was the caption, not the card: scene s6's word timings held a single word ("नै") from 19.83 to 22.48 s, so the
frame did not change for 2.65 s. The fixture is that reel's own words.json (71 words, 9 lines, max hold 2.88 s), and
the audio is clean: whisper on the same voice puts line 7 at 21.0-25.3 s, every word 0.1-0.7 s long.
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import align_words as a

FIXTURE = ROOT / 'tests' / 'fixtures' / 'venus_words_ne.json'
HEARD = ROOT / 'tests' / 'fixtures' / 'venus_heard_ne.json'


def words():
    return json.loads(FIXTURE.read_text())


def heard():
    """Whisper small on the reel's own voice.wav with language=ne, word timestamps: the audio's own words."""
    return [(h['w'], h['start'], h['end']) for h in json.loads(HEARD.read_text())]


def spans():
    return a.line_spans(words(), heard())


class HoldCapTests(unittest.TestCase):
    def test_the_estimate_holds_a_word_past_the_threshold(self):
        # the state the reel was rendered from
        assert a.max_hold(words()) > a.MAX_HOLD_S

    def test_no_word_ships_held_past_the_threshold(self):
        out, retimed = a.retime_lines(words(), spans())
        assert a.max_hold(out) <= a.MAX_HOLD_S
        assert retimed >= 1

    def test_the_real_reel_reports_that_its_cap_was_met(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / 'aligned.json'
            a.run(str(Path(d) / 'voice.wav'), str(FIXTURE), str(out), heard_path=str(HEARD), language='ne')
            rep = json.loads((Path(d) / 'align_report.json').read_text())
            assert rep['cap_met'] is True
            assert rep['shipped_max_hold_s'] <= a.MAX_HOLD_S

    def test_respacing_a_line_keeps_its_outer_span(self):
        before, after = words(), a.respace(words())[0]
        for line in {w['line'] for w in before}:
            b = [w for w in before if w['line'] == line]
            f = [w for w in after if w['line'] == line]
            assert b[0]['start'] == f[0]['start']
            assert abs(b[-1]['end'] - f[-1]['end']) < 1e-6

    def test_order_and_text_are_untouched(self):
        before, after = words(), a.respace(words())[0]
        assert [w['w'] for w in before] == [w['w'] for w in after]
        assert all(f['start'] <= f['end'] for f in after)
        for line in {w['line'] for w in before}:
            starts = [w['start'] for w in after if w['line'] == line]
            assert starts == sorted(starts)

    def test_a_line_that_is_already_fine_is_left_alone(self):
        fine = [{'w': 'a', 'start': 0.0, 'end': 0.4, 'line': 1},
                {'w': 'b', 'start': 0.4, 'end': 0.9, 'line': 1},
                {'w': 'c', 'start': 2.0, 'end': 2.4, 'line': 2},
                {'w': 'd', 'start': 2.4, 'end': 3.6, 'line': 2}]
        out, respaced = a.respace(fine)
        assert respaced == 0
        assert out == fine


class LineSpanTests(unittest.TestCase):
    """The audio, not the estimate, decides where a line starts."""

    def test_every_line_gets_a_span_in_order(self):
        sp = spans()
        assert len(sp) == 9
        assert all(b[0] >= a_[1] - 0.3 for a_, b in zip(sp, sp[1:]))
        assert all(b > a_ for a_, b in sp)

    def test_line_seven_lands_where_the_voice_says_it(self):
        # the voice says line 7 from 21.0 to 25.3 s; the reel's own estimate put it at 13.3-25.1
        s0, s1 = spans()[6]
        assert abs(s0 - 21.0) < 0.4 and abs(s1 - 25.3) < 0.4

    def test_a_line_that_slid_onto_its_neighbour_is_retimed(self):
        out, retimed = a.retime_lines(words(), spans())
        line7 = [w for w in out if w['line'] == 7]
        assert abs(line7[0]['start'] - 21.0) < 0.4
        assert retimed >= 1

    def test_no_spans_leaves_the_words_alone(self):
        out, retimed = a.retime_lines(words(), None)
        assert retimed == 0


class LanguageTests(unittest.TestCase):
    def test_the_reels_language_wins_over_the_english_default(self):
        import tempfile, os
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'words.json'
            p.write_text('[]')
            (Path(d) / 'lang.json').write_text('{"lang": "ne"}')
            assert a.pick_language(str(p), (), env={}) == 'ne'

    def test_kb_lang_wins_over_lang_json_and_the_flag_wins_over_both(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'words.json'
            p.write_text('[]')
            (Path(d) / 'lang.json').write_text('{"lang": "ne"}')
            assert a.pick_language(str(p), (), env={'KB_LANG': 'hi'}) == 'hi'
            assert a.pick_language(str(p), ('--lang', 'en'), env={'KB_LANG': 'hi'}) == 'en'

    def test_no_language_anywhere_is_english(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'words.json'
            p.write_text('[]')
            assert a.pick_language(str(p), (), env={}) == 'en'


class ShippedReportTests(unittest.TestCase):
    def test_a_misaligned_whisper_run_ships_the_estimate_and_says_why(self):
        # a heard list whose words sit far apart forces interpolation to hold one word too long
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            est = Path(d) / 'words.json'
            est.write_text(json.dumps([{'w': 'भिनस', 'start': 0.0, 'end': 0.3, 'line': 1},
                                       {'w': 'बिस्तारै', 'start': 0.3, 'end': 0.6, 'line': 1},
                                       {'w': 'घुम्छ', 'start': 0.6, 'end': 0.9, 'line': 1}]))
            heard = Path(d) / 'heard.json'
            heard.write_text(json.dumps([{'w': 'बीनस', 'start': 0.0, 'end': 0.4},
                                         {'w': 'बिस्तारे', 'start': 8.0, 'end': 9.0},
                                         {'w': 'गूम्चा', 'start': 9.0, 'end': 9.4}]))
            out = Path(d) / 'aligned.json'
            a.run(str(Path(d) / 'voice.wav'), str(est), str(out), heard_path=str(heard), language='ne')
            rep = json.loads((Path(d) / 'align_report.json').read_text())
            shipped = json.loads(out.read_text())
            assert 'held one word' in rep.get('why', '')
            assert rep['whisper_max_hold_s'] > a.MAX_HOLD_S
            assert rep['method'] == 'estimate'
            assert a.max_hold(shipped) == rep['shipped_max_hold_s']
            # no timing can caption three words spread over 9.4 s without a static stretch: said out loud
            assert rep['cap_met'] is False


if __name__ == '__main__':
    unittest.main()
