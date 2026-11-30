import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
from spoken_contract import check
class Spoken(unittest.TestCase):
 def lines(self,first,last='Do onions make you cry?'):return [{'text':first,'claims':['c1']},{'text':'Cutting releases an enzyme that starts the reaction.','claims':['c2']},{'text':last,'claims':[]}]
 def test_short_question(self):self.assertEqual(check(self.lines('Why do onions make you cry?')),[])
 def test_long_chemical_hook(self):self.assertTrue(check(self.lines('Cut an onion, and it makes propanethial-S-oxide. That is what tears your eyes.')))
 def test_nonsense(self):self.assertTrue(check(self.lines('Octopuses have three hearts.','Which heart is your brain using right now?')))
 def test_filler(self):self.assertTrue(check(self.lines("Here is a wild one.")))

 def test_long_mode_rejects_short(self):self.assertTrue(check(self.lines('Why do onions make you cry?'),long_form=True))
 def test_either_or_closing(self):self.assertTrue(check(self.lines('Why do onions make you cry?','Do you chop onions or cry?'),long_form=True))
