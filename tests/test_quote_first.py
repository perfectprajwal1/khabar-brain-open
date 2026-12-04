import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'validator'))
import quote_first
from fact_rules import single_official

class Split(unittest.TestCase):
 def test_sentences(self):
  s=quote_first.split_sentences('Neutron stars are very dense indeed. They weigh a fantastic amount! A teaspoon is heavy? Yes, it really is quite heavy indeed.')
  self.assertEqual(len(s),4)

class Features(unittest.TestCase):
 def test_number_unit_normalization(self):
  a=quote_first.features('Wait 60 seconds.')
  b=quote_first.features('Wait 1 minute.')
  self.assertTrue(a['quantities'] & b['quantities'])
 def test_year_vs_number(self):
  f=quote_first.features('In 1969 there were 3 missions.')
  self.assertIn('1969',f['years']); self.assertIn('3',f['numbers']); self.assertNotIn('1969',f['numbers'])
 def test_negation_hedges_absolutes(self):
  f=quote_first.features('It is not the only moon, and it may be about 400 years old.')
  self.assertTrue(f['negation']); self.assertIn('may',f['hedges']); self.assertIn('only',f['absolutes']); self.assertIn('about',f['hedges'])

class LineSupported(unittest.TestCase):
 Q=['The merger of binary neutron stars produces gravitational waves and is associated with kilonovae and short gamma-ray bursts.']
 def test_relaxed_on_filler_and_order(self):
  self.assertEqual(quote_first.line_supported('So when these binary neutron stars merge, they produce gravitational waves.',self.Q),[])
 def test_strict_on_numbers(self):
  self.assertTrue(quote_first.line_supported('Three binary neutron stars produce gravitational waves.',self.Q))
 def test_strict_on_absolutes(self):
  self.assertTrue(quote_first.line_supported('These are the only stars that produce gravitational waves.',self.Q))
 def test_strict_on_hedges(self):
  self.assertTrue(quote_first.line_supported('They maybe produce roughly ten waves.',self.Q))
 def test_strict_on_negation(self):
  self.assertTrue(quote_first.line_supported('They never produce gravitational waves.',self.Q))
 def test_strict_on_names(self):
  self.assertTrue(quote_first.line_supported('Gittins said binary neutron stars produce gravitational waves.',self.Q))
 def test_number_unit_conversion_ok(self):
  self.assertEqual(quote_first.line_supported('Astronauts waited 60 seconds.',['Astronauts waited 1 minute before opening the hatch.']),[])

class Disagree(unittest.TestCase):
 def test_number_conflict(self):
  self.assertTrue(quote_first.quotes_disagree('The star is 20 kilometres across.','The star is 30 kilometres across.'))
 def test_year_conflict(self):
  self.assertTrue(quote_first.quotes_disagree('It was found in 1969.','It was found in 1972.'))
 def test_no_conflict(self):
  self.assertFalse(quote_first.quotes_disagree('The star is about 20 kilometres across.','This star is roughly 20 kilometres across.'))
 def test_negation_conflict(self):
  self.assertTrue(quote_first.quotes_disagree('Frogs flood cells with glucose and survive frozen winter nights.','Frogs do not flood cells with glucose and survive frozen winter nights.'))

class BuildLedger(unittest.TestCase):
 def test_claims_are_verbatim_sentences(self):
  fact={'topic':'Neutron stars','claims':[
   {'id':'c1','sources':[{'org':'A','url':'http://a','quotes':['Most neutron stars that have been detected are pulsars.']},
                          {'org':'B','url':'http://b','quotes':['Most detected neutron stars are pulsars or in binaries.']}]},
   {'id':'c2','sources':[{'org':'A','url':'http://a','quotes':['Neutron stars spin rapidly due to angular momentum.']},
                          {'org':'B','url':'http://b','quotes':['They spin rapidly, retaining angular momentum.']}]}]}
  ledger,note=quote_first.build_ledger(fact,{})
  self.assertEqual(note,'ok')
  self.assertEqual(ledger['claims'][0]['text'],'Most neutron stars that have been detected are pulsars.')
 def test_thin_fact_dropped(self):
  fact={'topic':'X','claims':[{'id':'c1','sources':[{'org':'A','url':'http://a','quotes':['Only one source here.']}]}]}
  self.assertEqual(quote_first.build_ledger(fact,{})[1],'thin')
 def test_disagreement_drops_fact(self):
  fact={'topic':'X','claims':[
   {'id':'c1','sources':[{'org':'A','url':'http://a','quotes':['The star is 20 kilometres across.']},
                          {'org':'B','url':'http://b','quotes':['The star is 30 kilometres across.']}]},
   {'id':'c2','sources':[{'org':'A','url':'http://a','quotes':['Neutron stars spin rapidly due to angular momentum.']},
                          {'org':'B','url':'http://b','quotes':['They spin rapidly, retaining angular momentum.']}]}]}
  self.assertEqual(quote_first.build_ledger(fact,{})[1],'disagree')

class TierB(unittest.TestCase):
 def test_new_official_hosts(self):
  one=[{'url':'https://www.esa.int/x'}]
  self.assertTrue(single_official(one))
  self.assertTrue(single_official([{'url':'https://www.who.int/y'}]))
  self.assertTrue(single_official([{'url':'https://example.gov/z'}]))
 def test_two_sources_not_single(self):
  self.assertFalse(single_official([{'url':'https://www.esa.int/x'},{'url':'https://www.who.int/y'}]))
 def test_random_host_not_single(self):
  self.assertFalse(single_official([{'url':'https://livescience.com/x'}]))

if __name__=='__main__':unittest.main()
