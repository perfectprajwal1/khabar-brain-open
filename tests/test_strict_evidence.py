import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
from strict_evidence import full_quote_support,normalize_script,quantities
class StrictEvidence(unittest.TestCase):
 def test_minutes_not_seconds(self):
  e=full_quote_support('Formation peaks about30 seconds after damage.',['Chill for30 minutes before cutting.','Formation peaks about30 seconds after damage.'])
  self.assertTrue(any('number-unit' in x for x in e))
 def test_partial_support_refused(self):
  self.assertTrue(full_quote_support('The cornea contains sensory fibers that detect the chemical irritant.',['Onions cause eye irritation.','The cornea contains sensory fibers that detect the chemical irritant.']))
 def test_bag_of_words_not_enough(self):
  self.assertTrue(full_quote_support('A causes B.',['B causes A.','A causes B.']))
 def test_exact_whole_claim(self):self.assertEqual(full_quote_support('Onions release an enzyme.',['Cutting onions release an enzyme. More context.','The onions release an enzyme.']),[])
 def test_exact_unit_conversion(self):self.assertEqual(full_quote_support('Wait60 seconds.',['Wait1 minute.','Wait60 seconds.']),[])
 def test_same_unit_different_action(self):self.assertTrue(full_quote_support('Formation peaks after30 seconds.',['Chill onions for30 seconds.','Formation peaks after30 seconds.']))
 def test_conversion_different_action(self):self.assertTrue(full_quote_support('Formation peaks after60 seconds.',['Chill onions for1 minute.','Formation peaks after60 seconds.']))
 def test_inexact_conversion(self):self.assertTrue(full_quote_support('Wait61 seconds.',['Wait1 minute.','Wait61 seconds.']))
 def test_list_and_object(self):
  lines=[dict(n=1,text='Why onions?',claims=[],emotion='curious',role='hook')]
  self.assertEqual(normalize_script(lines),normalize_script({'lines':lines}))
 def test_invalid_output(self):
  for value in [None,{},['text'],{'lines':[{'text':'missing fields'}]}]:
   with self.assertRaises(ValueError):normalize_script(value)
