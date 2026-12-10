import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import emotion_rules as er

STYLES = er.load_styles()


def line(n, text, emotion, role='body'):
    return {'n': n, 'text': text, 'emotion': emotion, 'role': role}


class StylesFile(unittest.TestCase):
    def test_shipped_styles_pass_the_hard_rules(self):
        for key, style in STYLES.items():
            self.assertLessEqual(len(er.style_words(style)), 6, key)
            self.assertTrue(er.is_english(style), key)
            self.assertEqual(er.persona_hits(style), [], key)


class HardStops(unittest.TestCase):
    def test_unknown_key_stops_and_names_line_and_key(self):
        lines = [line(1, 'नेपालमा बिजुलीको मूल्य किन बढ्छ?', 'excited', 'hook'),
                 line(2, 'यो वर्ष दर फेरि बढ्यो।', 'thrilled')]
        with self.assertRaises(er.EmotionError) as ctx:
            er.enforce(lines, STYLES)
        msg = str(ctx.exception)
        self.assertIn('line 2', msg)
        self.assertIn('thrilled', msg)

    def test_missing_key_stops(self):
        with self.assertRaises(er.EmotionError) as ctx:
            er.enforce([line(1, 'एउटा कुरा।', '')], STYLES)
        self.assertIn('line 1', str(ctx.exception))

    def test_no_silent_remap(self):
        # the old EMO_FIX map turned 'friendly' into 'conversational'; now it stops instead
        with self.assertRaises(er.EmotionError) as ctx:
            er.enforce([line(1, 'एउटा कुरा।', 'friendly')], STYLES)
        self.assertIn('friendly', str(ctx.exception))

    def test_direction_inside_text_stops(self):
        bad = line(1, '[DELIVERY ONLY, DO NOT SPEAK: curious] नेपालमा मूल्य बढ्छ?', 'curious', 'hook')
        with self.assertRaises(er.EmotionError) as ctx:
            er.enforce([bad], STYLES)
        self.assertIn('line 1', str(ctx.exception))
        self.assertIn('direction', str(ctx.exception))

    def test_style_too_long_and_persona_stop(self):
        styles = dict(STYLES)
        styles['excited'] = 'excited, energetic, upbeat, fast, bright, lively, punchy'
        with self.assertRaises(er.EmotionError):
            er.enforce([line(1, 'हुन्छ?', 'excited', 'hook')], styles)
        styles['excited'] = 'excited young male voice'
        with self.assertRaises(er.EmotionError) as ctx:
            er.enforce([line(1, 'हुन्छ?', 'excited', 'hook')], styles)
        self.assertIn('persona', str(ctx.exception))


class Repair(unittest.TestCase):
    def _reel(self):
        return [
            line(1, 'नेपालमा बिजुलीको मूल्य किन बर्सेनि बढ्छ?', 'serious', 'hook'),
            line(2, 'यो वर्ष महसुल दर फेरि बढ्यो।', 'serious'),
            line(3, 'नेपाल विद्युत् प्राधिकरणले नयाँ दर तोक्छ।', 'serious'),
            line(4, 'पहिलो तह सबैभन्दा सस्तो हुन्छ।', 'serious'),
            line(5, 'बिल १५ प्रतिशत बढ्यो।', 'laughing'),
            line(6, 'तपाईंको घरमा पनि यस्तै भयो?', 'playful', 'takeaway'),
        ]

    def test_repair_fixes_the_arc_without_touching_words(self):
        lines = self._reel()
        words = [l['text'] for l in lines]
        fixed, report = er.enforce(lines, STYLES, names=['नेपाल विद्युत् प्राधिकरण'])
        self.assertEqual([l['text'] for l in fixed], words)
        self.assertGreaterEqual(len({l['emotion'] for l in fixed}), 4)
        self.assertIn(fixed[0]['emotion'], er.HIGH_ENERGY)
        self.assertEqual(er.check(fixed, STYLES, names=['नेपाल विद्युत् प्राधिकरण']), [])
        self.assertTrue(report['changes'])

    def test_fact_lines_use_only_safe_tags(self):
        fixed, _ = er.enforce(self._reel(), STYLES, names=['नेपाल विद्युत् प्राधिकरण'])
        self.assertIn(fixed[4]['emotion'], er.FACT_SAFE)   # carries १५ प्रतिशत
        self.assertIn(fixed[2]['emotion'], er.FACT_SAFE)   # carries the org name

    def test_one_laugh_max(self):
        lines = [line(1, 'किन बढ्छ?', 'excited', 'hook'), line(2, 'दर बढ्यो।', 'laughing'),
                 line(3, 'फेरि बढ्यो।', 'giggly'), line(4, 'बिल आयो।', 'serious'),
                 line(5, 'तपाईंलाई कस्तो लाग्यो?', 'curious', 'takeaway')]
        fixed, _ = er.enforce(lines, STYLES)
        self.assertLessEqual(len([l for l in fixed if l['emotion'] in er.LAUGH]), 1)

    def test_lift_after_sad_and_low_beat_before_fact(self):
        lines = [line(1, 'किन बढ्छ?', 'excited', 'hook'), line(2, 'यो वर्ष दर बढ्यो।', 'sad'),
                 line(3, 'धेरै परिवारलाई गाह्रो भयो।', 'sad'), line(4, 'तपाईंलाई कस्तो लाग्यो?', 'curious', 'takeaway')]
        fixed, _ = er.enforce(lines, STYLES)
        self.assertNotIn(fixed[2]['emotion'], er.HEAVY)

    def test_negative_only_on_problem_lines(self):
        lines = [line(1, 'किन बढ्छ?', 'excited', 'hook'), line(2, 'दर सधैं फेरिन्छ।', 'frustrated'),
                 line(3, 'प्राधिकरणले दर तोक्छ।', 'calm'), line(4, 'तपाईंलाई कस्तो लाग्यो?', 'curious', 'takeaway')]
        fixed, _ = er.enforce(lines, STYLES)
        self.assertNotIn(fixed[1]['emotion'], er.NEGATIVE)  # no problem marker in line 2

    def test_clean_reel_passes_untouched(self):
        lines = [line(1, 'किन बढ्छ थाहा छ?', 'excited', 'hook'), line(2, 'एक छिन सोच्नुस्।', 'thoughtful'),
                 line(3, 'दर हरेक वर्ष फेरिन्छ।', 'serious'), line(4, 'बिल १५ प्रतिशत बढ्यो।', 'neutral'),
                 line(5, 'तपाईंलाई कस्तो लाग्यो?', 'warm', 'takeaway')]
        fixed, report = er.enforce(lines, STYLES)
        self.assertEqual(report['changes'], [])
        self.assertEqual([l['emotion'] for l in fixed], [l['emotion'] for l in lines])


class Names(unittest.TestCase):
    def test_publisher_names_come_from_the_ledger(self):
        claims = [{'id': 'c1', 'sources': [{'publisher': 'नेपाल विद्युत् प्राधिकरण'}, {'publisher': 'कान्तिपुर'}]}]
        self.assertEqual(er.names_from_claims(claims), ['नेपाल विद्युत् प्राधिकरण', 'कान्तिपुर'])


if __name__ == '__main__':
    unittest.main()


class ConflictingRules(unittest.TestCase):
    def test_hook_with_a_number_keeps_its_energy(self):
        # "hook in the high-energy set" vs "number line uses only neutral/confident/warm": the hook wins on line 1
        lines = [line(1, 'बिजुलीको मूल्य १५ प्रतिशत बढ्यो', 'excited', 'hook'),
                 line(2, 'यो वर्ष महसुल दर फेरियो।', 'serious'),
                 line(3, 'तपाईंलाई कस्तो लाग्यो?', 'warm', 'takeaway')]
        fixed, report = er.enforce(lines, STYLES)
        self.assertEqual(fixed[0]['emotion'], 'excited')
        self.assertEqual(report['after'], [])

    def test_number_dense_script_is_not_blocked(self):
        lines = [line(1, 'किन बढ्यो?', 'excited', 'hook'),
                 line(2, 'दर १५ प्रतिशत बढ्यो।', 'neutral'),
                 line(3, 'बिल ३ सय रुपैयाँ बढ्यो।', 'neutral'),
                 line(4, 'तपाईंलाई कस्तो लाग्यो?', 'confident', 'takeaway')]
        fixed, report = er.enforce(lines, STYLES)
        self.assertEqual(report['after'], [])


class HouseStyle(unittest.TestCase):
    def test_curious_hook_is_high_energy(self):
        self.assertIn('curious', er.HIGH_ENERGY)
        lines = [line(1, 'नेपालमा मूल्य किन बढ्छ?', 'curious', 'hook'),
                 line(2, 'एक छिन सोच्नुस्।', 'thoughtful'),
                 line(3, 'दर हरेक वर्ष फेरिन्छ।', 'serious'),
                 line(4, 'बिल १५ प्रतिशत बढ्यो।', 'neutral'),
                 line(5, 'तपाईंको घरमा पनि यस्तै भयो?', 'curious', 'takeaway')]
        fixed, report = er.enforce(lines, STYLES)
        self.assertEqual(report['changes'], [])
        self.assertEqual([l['emotion'] for l in fixed], [l['emotion'] for l in lines])

    def test_question_closing_may_stay_curious(self):
        lines = [line(1, 'किन बढ्छ?', 'curious', 'hook'), line(2, 'सोच्नुस्।', 'thoughtful'),
                 line(3, 'दर फेरिन्छ।', 'serious'), line(4, 'बिल बढ्यो।', 'neutral'),
                 line(5, 'तपाईंलाई कस्तो लाग्यो?', 'curious', 'takeaway')]
        _, report = er.enforce(lines, STYLES)
        self.assertEqual(report['changes'], [])

    def test_question_closing_with_a_number_is_still_fact_safe(self):
        lines = [line(1, 'किन बढ्छ?', 'curious', 'hook'), line(2, 'सोच्नुस्।', 'thoughtful'),
                 line(3, 'दर फेरिन्छ।', 'serious'), line(4, 'बिल बढ्यो।', 'neutral'),
                 line(5, 'तपाईंको बिल १५ प्रतिशत बढ्यो?', 'curious', 'takeaway')]
        fixed, _ = er.enforce(lines, STYLES)
        self.assertIn(fixed[4]['emotion'], er.FACT_SAFE)
