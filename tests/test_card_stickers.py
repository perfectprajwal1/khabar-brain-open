import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import card_stickers as cs


def scene(text, role=''):
    return {'narration': text, 'title': text, 'kinetic_role': role}


class Stickers(unittest.TestCase):
    def test_hook_gets_the_bolt_and_closing_stays_clean(self):
        scenes = [scene('किन बढ्छ?', 'hook'), scene('दर बढ्यो।'), scene('प्रयोग बढ्दा दर बढ्छ।'),
                  scene('बिल आयो।'), scene('तपाईंको घरमा यस्तै छ?', 'final')]
        n = cs.attach(scenes)
        self.assertEqual(scenes[0]['art'], {'icon': 'bolt'})
        self.assertNotIn('art', scenes[-1])
        self.assertGreaterEqual(n, 1)

    def test_at_most_two_fact_cards(self):
        scenes = [scene('किन?', 'hook')] + [scene('महसुल दर बढ्यो।') for _ in range(4)] + [scene('अन्त्य', 'final')]
        cs.attach(scenes)
        self.assertEqual(sum(1 for s in scenes if s.get('art')), 3)   # hook plus two facts

    def test_money_and_usage_pick_different_glyphs(self):
        self.assertEqual(cs.pick('महसुल दर बढ्यो।'), 'rupee-np')
        self.assertEqual(cs.pick('प्रयोग बढ्दा खपत बढ्छ।'), 'gauge')
        self.assertIsNone(cs.pick('आज म एउटा कुरा सुनाउँछु।'))

    def test_card_that_leaves_room_gets_a_sticker(self):
        # a capped 96px card of this length wraps to four lines and leaves the bottom-right clear
        text = 'नेपाल विद्युत् प्राधिकरणले हरेक वर्ष नयाँ महसुल दर सार्वजनिक गर्छ र त्यो दर सबै उपभोक्तालाई लागू हुन्छ'
        scenes = [scene('किन बढ्छ?', 'hook'), scene(text), scene('अन्त्य', 'final')]
        cs.attach(scenes)
        self.assertIn('art', scenes[1])

    def test_card_with_no_room_gets_no_sticker(self):
        # six or more lines of type reach the bottom-right corner, so no sticker there
        long_text = 'नेपाल विद्युत् प्राधिकरणले हरेक वर्ष नयाँ महसुल दर सार्वजनिक गर्छ र त्यो दर सबै उपभोक्तालाई लागू हुन्छ ' * 2
        scenes = [scene('किन बढ्छ?', 'hook'), scene(long_text), scene('अन्त्य', 'final')]
        cs.attach(scenes)
        self.assertNotIn('art', scenes[1])

    def test_every_id_has_a_glyph(self):
        src = (Path(__file__).resolve().parents[1] / 'dev/thunder-top/stickerArt.ts').read_text()
        for icon in cs.AVAILABLE:
            self.assertIn('"%s":' % icon, src, icon)
