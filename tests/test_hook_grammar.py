import sys,os,unittest
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','scripts'))
import readability as r

BAD=["What is prey allowing the ant for?","What is maim the prey allowing for?",
     "What is Flamingos get their pink for?","What is pink color from the food?","What is food they eat for?","What is internal mechanism for?","What is internal mechanism?"]
GOOD=["What are diatom genes?","Which octopus is mimicked?","Mercury's year lasts 88 Earth days.","Jaws snap shut fast."]

class HookGrammar(unittest.TestCase):
    def test_bad_hooks_rejected(self):
        for h in BAD: self.assertTrue(r.hook_errors(h),h)
    def test_good_hooks_pass(self):
        for h in GOOD: self.assertEqual(r.hook_errors(h),[],h)
    def test_line_errors_flags_hook(self):
        errs=r.line_errors([{'n':1,'text':BAD[0]}])
        self.assertTrue(any('not a real question' in e for e in errs))
if __name__=='__main__':unittest.main()
