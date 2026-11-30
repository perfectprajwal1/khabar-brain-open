import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
from PIL import Image
from reel_style import STYLE,tint_icon
class HouseStyleTest(unittest.TestCase):
    def test_approved_colour_and_alpha(self):
        self.assertEqual(STYLE['icon'],'#FFDC00')
        self.assertEqual(STYLE['id'],'km-red-yellow')
        im=Image.new('RGBA',(1,1),(5,99,201,80))
        self.assertEqual(tint_icon(im).getpixel((0,0)),(255,220,0,80))
if __name__=='__main__':unittest.main()
