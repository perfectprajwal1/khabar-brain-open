import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
from card_scene import add_card_scene, MIN_SLOT_S

WORDS = [{'line': 1, 'start': 0.0, 'end': 2.0}, {'line': 2, 'start': 2.5, 'end': 5.0}, {'line': 3, 'start': 5.5, 'end': 24.0}]
VIS = {'template': 'counter', 'title': 'Thirty [[years]] frozen', 'number': 30}


def tl(dur=30.0):
    return {'duration_s': dur, 'topic_label': 'Tardigrades survive space', 'scenes': [{'id': 's0', 'at_s': 0.0}]}


class CardScene(unittest.TestCase):
    def test_tail_slot_inserted(self):
        t = tl()
        slot = add_card_scene(t, dict(VIS), WORDS)
        self.assertAlmostEqual(slot, 5.5)  # 30 - (24 + 0.5)
        sc = t['scenes'][-1]
        self.assertEqual(sc['id'], 'card')
        self.assertEqual(sc['card_video'], {'src': 'card.mp4'})
        self.assertAlmostEqual(sc['at_s'], 24.5)
        self.assertEqual(sc['visual_intent'], {'kind': 'card'})

    def test_slot_capped(self):
        t = tl(dur=60.0)
        slot = add_card_scene(t, dict(VIS), WORDS)
        self.assertEqual(slot, 7.0)
        self.assertAlmostEqual(t['scenes'][-1]['at_s'], 53.0)

    def test_short_tail_skips(self):
        t = tl(dur=26.0)  # only 1.5s free after the last word
        self.assertIsNone(add_card_scene(t, dict(VIS), WORDS))
        self.assertEqual(len(t['scenes']), 1)

    def test_min_slot_boundary(self):
        t = tl(dur=24.0 + 0.5 + MIN_SLOT_S)
        self.assertEqual(add_card_scene(t, dict(VIS), WORDS), MIN_SLOT_S)


if __name__ == '__main__':
    unittest.main()
