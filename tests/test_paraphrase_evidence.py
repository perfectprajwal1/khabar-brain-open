import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
from strict_evidence import full_quote_support,full_quote_support_paraphrase
from two_step_script import validate_ledger

# pk 2026-12-04 'Yes lose' via main: discovered-fact evidence acceptance allows
# controlled paraphrase - all claim content tokens present per source, IN ORDER -
# instead of one contiguous verbatim run. Negation, numbers and units stay strict.
# The strict contiguous rule for pack/NASA-ledger paths is unchanged.

CLAIM='Moon smells like gunpowder.'
Q_GAP_A='The Moon, Apollo astronauts reported, smells like gunpowder.'
Q_GAP_B='Lunar soil has a distinct scent: the Moon smells like spent gunpowder.'
Q_EXACT_A='Astronauts say the Moon smells like gunpowder.'
Q_EXACT_B='Everyone agrees the Moon smells like gunpowder.'

class ParaphraseSupport(unittest.TestCase):
 def test_paraphrase_accepts_ordered_tokens_with_gaps(self):
  self.assertEqual(full_quote_support_paraphrase(CLAIM,[Q_GAP_A,Q_GAP_B]),[])
 def test_strict_still_requires_contiguous_run(self):
  self.assertTrue(full_quote_support(CLAIM,[Q_GAP_A,Q_GAP_B]))
 def test_strict_still_accepts_contiguous_run(self):
  self.assertEqual(full_quote_support(CLAIM,[Q_EXACT_A,Q_EXACT_B]),[])
  self.assertEqual(full_quote_support_paraphrase(CLAIM,[Q_EXACT_A,Q_EXACT_B]),[])
 def test_paraphrase_rejects_unordered_tokens(self):
  self.assertTrue(full_quote_support_paraphrase(CLAIM,['Gunpowder smells like the Moon.',Q_GAP_A]))
 def test_paraphrase_rejects_negation_mismatch(self):
  self.assertTrue(any('negation' in x for x in full_quote_support_paraphrase(
   'Moon does not smell like gunpowder.',[Q_EXACT_A,Q_EXACT_B])))
 def test_paraphrase_number_unit_conversion_still_works(self):
  self.assertEqual(full_quote_support_paraphrase('Astronauts waited 60 seconds.',
   ['Astronauts waited 1 minute before opening the hatch.','Astronauts waited 60 seconds.']),[])
 def test_paraphrase_rejects_number_mismatch(self):
  self.assertTrue(full_quote_support_paraphrase('Astronauts waited 61 seconds.',
   ['Astronauts waited 1 minute.','Astronauts waited 61 seconds.']))
 def test_paraphrase_min_quotes(self):
  self.assertTrue(any('required' in x for x in full_quote_support_paraphrase(CLAIM,[Q_EXACT_A],min_quotes=2)))

PAD=(' Background text. '*60)
PAGES=[{'url':'https://en.wikipedia.org/wiki/Moon','text':PAD+Q_GAP_A+' The lunar soil smells like gunpowder, they said.'+PAD},
       {'url':'https://example.gov/moon','text':PAD+Q_GAP_B+' Everyone reports the lunar soil smells like gunpowder.'+PAD}]
LEDGER={'topic':'Moon smell','claims':[
 {'id':'c1','text':CLAIM,'sources':[{'publisher':'A','url':'https://en.wikipedia.org/wiki/Moon','quote':Q_GAP_A},
                                    {'publisher':'B','url':'https://example.gov/moon','quote':Q_GAP_B}]},
 {'id':'c2','text':'Lunar soil smells like gunpowder.','sources':[{'publisher':'A','url':'https://en.wikipedia.org/wiki/Moon','quote':'The lunar soil smells like gunpowder, they said.'},
                                    {'publisher':'B','url':'https://example.gov/moon','quote':'Everyone reports the lunar soil smells like gunpowder.'}]}]}

class ValidateLedgerParaphraseFlag(unittest.TestCase):
 def test_paraphrase_path_accepts(self):
  self.assertEqual(validate_ledger(dict(LEDGER),PAGES,paraphrase=True),[])
 def test_default_path_unchanged_rejects(self):
  self.assertTrue(validate_ledger(dict(LEDGER),PAGES))
 def test_paraphrase_path_still_rejects_unsupported(self):
  bad={'topic':'Moon smell','claims':[
   dict(LEDGER['claims'][0]),
   {'id':'c2','text':'Moon smells like cheese.','sources':[{'publisher':'A','url':'https://en.wikipedia.org/wiki/Moon','quote':Q_GAP_A},
                                   {'publisher':'B','url':'https://example.gov/moon','quote':Q_GAP_B}]}]}
  bad['claims'][0]['sources']=list(LEDGER['claims'][0]['sources'])
  self.assertTrue(validate_ledger(bad,PAGES,paraphrase=True))

if __name__=='__main__':unittest.main()

class ReorderRelaxation(unittest.TestCase):
 # pk 2026-12-09 'yes if need' via main, trigger: runs 48219214206/48220375297 -
 # genuine two-source pairs (solar-system, m87, mars, animal-1997) died ONLY on
 # token order. allow_reorder keeps two-source, numbers, negation, full token
 # presence; only the word order requirement relaxes. Default stays strict.
 def test_reorder_accepts_genuine_paraphrase(self):
  claim='The Solar System takes about 230 million years to orbit the galactic center.'
  q='It takes the Solar System about 230 million years to complete an orbit of the galactic center, astronomers say.'
  self.assertTrue(full_quote_support_paraphrase(claim,[q,q]))                      # strict order still rejects
  self.assertEqual(full_quote_support_paraphrase(claim,[q,q],allow_reorder=True),[]) # reorder accepts
 def test_reorder_still_rejects_missing_tokens(self):
  claim='The Solar System takes about 230 million years to orbit the galactic center.'
  q='It takes the Solar System ages to complete an orbit of the galaxy.'
  self.assertTrue(full_quote_support_paraphrase(claim,[q,q],allow_reorder=True))
 def test_reorder_still_rejects_number_mismatch(self):
  claim='The Solar System takes about 230 million years to orbit the galactic center.'
  q='It takes the Solar System about 240 million years to complete an orbit of the galactic center.'
  self.assertTrue(full_quote_support_paraphrase(claim,[q,q],allow_reorder=True))  # 230 not in quote: containment fails
 def test_reorder_still_rejects_negation_flip(self):
  claim='The Solar System does not take 230 million years to orbit the galactic center.'
  q='It takes the Solar System about 230 million years to complete an orbit of the galactic center.'
  self.assertTrue(any('negation' in x for x in full_quote_support_paraphrase(claim,[q,q],allow_reorder=True)))

class UnionCoverage(unittest.TestCase):
 # pk 2026-12-09 'Loosen it' via main: excerpted quotes never repeat a whole claim,
 # so under allow_reorder the UNION of independent sources' quotes may carry every
 # proposition token; the topic anchors the subject; connectives carry no truth.
 # Numbers, negation, the two-source minimum and per-quote checks are untouched.
 W_CLAIM='Wombats poop cubes, and their intestines shape the cubes.'
 W_Q=['has block-like poops because of the shape of its intestines',
      'The cube shape is formed within the intestines']
 def test_union_of_excerpts_supports_claim(self):
  self.assertEqual(full_quote_support_paraphrase(self.W_CLAIM,self.W_Q,allow_reorder=True,topic='Wombats poop cubes'),[])
 def test_union_default_still_strict(self):
  self.assertTrue(full_quote_support_paraphrase(self.W_CLAIM,self.W_Q))  # no allow_reorder: untouched
 def test_union_still_rejects_uncarried_predicate(self):
  claim='Sea otters sleep close together, and sometimes hold paws, to avoid drifting apart.'
  q=['sea otters sometimes hold hands while sleeping so they don\'t drift away from their raft',
     'even hold paws while sleeping to prevent themselves from drifting apart']
  self.assertTrue(full_quote_support_paraphrase(claim,q,allow_reorder=True,topic='Sea otters hold paws'))  # close/together/avoid uncarried
 def test_union_still_rejects_number_mismatch(self):
  claim='Wombats poop 90 cubes a day.'
  self.assertTrue(full_quote_support_paraphrase(claim,self.W_Q,allow_reorder=True,topic='Wombats poop cubes'))
