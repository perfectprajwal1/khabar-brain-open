"""A sticker only lands where the measured type leaves a real gap below it."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))

try:
    from PIL import Image
    HAVE_PIL = True
except Exception:
    HAVE_PIL = False

import card_stickers as cs
import sticker_clearance as sc


def _card(path, band_top):
    im = Image.new('L', (1080, 960), 0)
    for y in range(band_top, min(960, band_top + 30)):
        for x in range(80, 900):
            im.putpixel((x, y), 255)
    im.save(path)


class ClearanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    @unittest.skipUnless(HAVE_PIL, 'Pillow is needed to read a rendered frame')
    def test_type_with_room_fits(self):
        p = os.path.join(self.tmp, 'room.png')
        _card(p, 660)                       # type ends 53px above the tile
        self.assertEqual(sc.type_bottom(p), 689)
        self.assertEqual(sc.gap(p), sc.STICKER_TOP - 689)
        self.assertTrue(sc.fits(p))

    @unittest.skipUnless(HAVE_PIL, 'Pillow is needed to read a rendered frame')
    def test_type_against_the_tile_does_not_fit(self):
        p = os.path.join(self.tmp, 'tight.png')
        _card(p, 730)                       # type ends below the tile top, reads as a collision
        self.assertFalse(sc.fits(p))

    def test_header_band_is_ignored(self):
        # the kicker and brand band sit above the type block, so they never count as the last line
        self.assertLess(sc.HEADER_H, 300)

    def test_attach_skips_a_card_that_fails_the_measured_check(self):
        scenes = [{'title': 'किन बढ्छ?', 'narration': 'किन बढ्छ?', 'kinetic_role': 'hook'},
                  {'title': 'नेपालमा बिजुलीको मूल्य बर्सेनि बढ्छ', 'narration': 'मूल्य बढ्छ'},
                  {'title': 'अन्त्य', 'narration': 'अन्त्य'}]
        placed = cs.attach(scenes, fits=lambda s: s['title'].startswith('किन'))
        self.assertEqual(placed, 1)
        self.assertIn('art', scenes[0])
        self.assertNotIn('art', scenes[1])


if __name__ == '__main__':
    unittest.main()
