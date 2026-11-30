import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
from fetched_quote_bank import quote_bank,resolve
from strict_evidence import full_quote_support
class QuoteBank(unittest.TestCase):
 def setUp(self):
  self.pages=[{'publisher':'A','url':'https://a.invalid','text':'Cutting onions releases an enzyme. More than enough short sentence.'},{'publisher':'B','url':'https://b.invalid','text':'An enzyme called alliinase is released by cutting an onion.'}]
  self.bank=quote_bank(self.pages)
 def test_refs_copy_actual_text(self):
  d=resolve({'claims':[{'id':'c1','text':'test','quote_ids':['p0s0','p1s0']}]},self.bank)
  self.assertEqual(d['claims'][0]['sources'][0]['quote'],'Cutting onions releases an enzyme.')
 def test_invented_reference_blocked(self):
  with self.assertRaises(ValueError):resolve({'claims':[{'id':'c1','text':'x','quote_ids':['p0s0','invented']}]},self.bank)
 def test_injected_quotes_blocked(self):
  with self.assertRaises(ValueError):resolve({'claims':[{'id':'c1','text':'x','quote_ids':['p0s0','p1s0'],'sources':[]}]},self.bank)
 def test_safe_inflection_articles(self):self.assertEqual(full_quote_support('Cutting an onion releases an enzyme.',['Cutting onions releases an enzyme.','Cutting an onion released the enzyme.']),[])
 def test_controlled_active_passive(self):self.assertEqual(full_quote_support('Cut onion release enzyme called alliinase.',['An enzyme called alliinase is released by cutting an onion.','Cut onion release enzyme called alliinase.']),[])
 def test_negation_not_dropped(self):self.assertTrue(full_quote_support('Onions release enzyme.',['Onions do not release enzyme.','Onions release enzyme.']))
 def test_reverse_action_still_blocks(self):self.assertTrue(full_quote_support('Enzyme causes tears.',['Tears cause enzyme.','Enzyme causes tears.']))
 def test_compact_bank_preserves_refs(self):
  from fetched_quote_bank import compact_bank
  small=compact_bank(self.bank,'onions',max_bytes=400)
  self.assertTrue(small)
  for key,value in small.items():self.assertEqual(value,self.bank[key])
 def test_compact_prompt_budget(self):
  from fetched_quote_bank import compact_bank
  from two_step_script import ledger_prompt
  pages=[dict(publisher=str(i),url='https://source'+str(i)+'.invalid',text=' '.join('Onions release an enzyme with an exactly preserved fetched sentence number'+str(n)+'.' for n in range(150))) for i in range(2)]
  bank=compact_bank(quote_bank(pages),'onions')
  prompt=ledger_prompt('onions',pages,[],bank)
  self.assertLessEqual(len(prompt.encode())+1200,6000)
  self.assertEqual(len({r['publisher'] for r in bank.values()}),2)
