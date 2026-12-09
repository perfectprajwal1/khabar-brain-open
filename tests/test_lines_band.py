import sys,os,unittest
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','scripts'))
from spoken_contract import check

def mk(n,words_each):
    out=[{'text':'Quick spoken opener now'}]
    out+= [{'text':' '.join(['word']*words_each)} for _ in range(n-1)]
    return out

class LinesBand(unittest.TestCase):
    def line_errs(self,n,w):
        return [e for e in check(mk(n,w),long_form=True) if 'lines' in e and 'must contain' in e]
    def test_seven_and_eleven_lines_ok(self):
        self.assertEqual(self.line_errs(7,13),[])
        self.assertEqual(self.line_errs(11,8),[])
    def test_five_and_twelve_lines_still_rejected(self):
        self.assertTrue(self.line_errs(5,20))
        self.assertTrue(self.line_errs(12,7))
    def test_word_band_unchanged(self):
        errs=check(mk(7,6),long_form=True)
        self.assertTrue(any('75-95 words' in e for e in errs))
if __name__=='__main__':unittest.main()
