import sys, unittest, copy
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
from card_spec import validate_spec, build_visual

CL = [{'id': 'c1', 'text': 'Octopuses have three hearts.'},
      {'id': 'c2', 'text': 'Two hearts pump blood to the gills and the third pumps it to the rest of the body.'},
      {'id': 'c3', 'text': 'Octopus blood is copper-based, not iron-based.'}]
OK = {'template': 'beats', 'title': 'Octopus: three [[hearts]]', 'tag_icon': 'heart', 'kicker': 'Science fact', 'number': 3, 'number_label': 'hearts',
      'number_sub': 'in one octopus', 'number_claims': ['c1'],
      'rows': [{'icon': 'heart', 'left': '2 hearts', 'right': 'to the gills', 'badge': 'pump', 'badge_icon': 'lightning', 'claims': ['c2']},
               {'icon': 'heart', 'left': '1 heart', 'right': 'to the body', 'badge': 'pump', 'badge_icon': 'lightning', 'claims': ['c2']}],
        'stamp': 'COPPER BLOOD', 'stamp_claims': ['c3']}


class T(unittest.TestCase):
    def errs(self, **kw):
        s = copy.deepcopy(OK); s.update(kw); return validate_spec(s, CL)[0]

    def test_ok(self):
        self.assertEqual(self.errs(), [])
        self.assertEqual(build_visual(OK)['rows'][0]['left'], '2 hearts')

    def test_unsupported_number(self):
        self.assertTrue(any('not in the cited claims' in e for e in self.errs(number=9)))

    def test_bad_icon_and_template(self):
        self.assertTrue(self.errs(tag_icon='rocket'))
        self.assertTrue(self.errs(template='free_html'))

    def test_unknown_claim_and_missing_cites(self):
        self.assertTrue(any('unknown claim' in e for e in self.errs(stamp_claims=['c9'])))
        self.assertTrue(any('needs stamp_claims' in e for e in self.errs(stamp_claims=[])))

    def test_limits(self):
        self.assertTrue(self.errs(stamp='THIS IS FAR TOO LONG A STAMP'))
        self.assertTrue(self.errs(title='No red word here'))
        self.assertTrue(self.errs(title='A [[b]] [[c]] d'))
        self.assertTrue(self.errs(rows=OK['rows'] + OK['rows']))

    def test_line_fit(self):
        self.assertTrue(self.errs(title='A very long [[headline]] that wraps'))
        r = copy.deepcopy(OK['rows']); r[0]['right'] = 'to the gills and then some more words'
        self.assertTrue(self.errs(rows=r))

    def test_language_and_markup(self):
        self.assertTrue(self.errs(stamp='रगत'))
        self.assertTrue(self.errs(number_sub='<b>x</b>'))
        self.assertTrue(self.errs(stamp='HEART \U0001F499'))


if __name__ == '__main__':
    unittest.main()


CL2 = [{'id': 'c1', 'text': 'A tardigrade survives 30 years frozen and 10 days in open space.'},
       {'id': 'c2', 'text': 'It curls into a tun and loses 97 percent of its body water.'},
       {'id': 'c3', 'text': 'The vacuum of space did not kill most of them.'}]


class NewTemplates(unittest.TestCase):
    def test_counter_ok_and_rules(self):
        s = {'template': 'counter', 'title': 'Thirty [[years]] frozen', 'tag_icon': 'snowflake', 'number': 30, 'number_label': 'years', 'number_sub': 'frozen, then alive', 'number_claims': ['c1']}
        self.assertEqual(validate_spec(s, CL2)[0], [])
        self.assertEqual(build_visual(s)['number'], 30)
        self.assertTrue(validate_spec({**s, 'number': 99}, CL2)[0])     # 99 not in claims
        self.assertTrue(validate_spec({**s, 'rows': [{'icon': 'sun', 'left': 'x', 'claims': ['c1']}]}, CL2)[0])  # counter shows no rows
        self.assertTrue(validate_spec({**s, 'number': None}, CL2)[0])    # counter needs a number

    def test_compare_bars(self):
        s = {'template': 'compare_bars', 'title': 'Frozen vs [[space]]', 'tag_icon': 'sun', 'unit': 'days',
             'a': {'label': 'in space', 'value': 10, 'claims': ['c1']}, 'b': {'label': 'frozen years', 'value': 30, 'claims': ['c1']}}
        self.assertEqual(validate_spec(s, CL2)[0], [])
        self.assertTrue(validate_spec({**s, 'b': {'label': 'frozen years', 'value': 10, 'claims': ['c1']}}, CL2)[0])  # same values
        self.assertTrue(validate_spec({**s, 'a': {'label': 'in space', 'value': 99, 'claims': ['c1']}}, CL2)[0])    # unsupported
        self.assertTrue(validate_spec({**s, 'unit': ''}, CL2)[0])

    def test_gauge(self):
        s = {'template': 'gauge', 'title': 'Almost no [[water]] left', 'tag_icon': 'drop', 'numerator': 97, 'denominator': 100,
             'label': 'body water gone', 'low_label': 'wet', 'high_label': 'dry', 'claims': ['c2']}
        # 100 not literally in the claim, so this must fail, then pass with 97/97 removed denominator trick is not allowed either
        self.assertTrue(validate_spec(s, CL2)[0])
        s2 = {'template': 'gauge', 'title': 'Space vs [[frozen]]', 'tag_icon': 'drop', 'numerator': 10, 'denominator': 30,
              'label': 'days vs years', 'low_label': 'space', 'high_label': 'frozen', 'claims': ['c1']}
        self.assertEqual(validate_spec(s2, CL2)[0], [])
        self.assertTrue(validate_spec({**s2, 'numerator': 31}, CL2)[0])  # numerator > denominator
        self.assertTrue(validate_spec({**s2, 'claims': []}, CL2)[0])

    def test_table(self):
        s = {'template': 'table', 'title': 'Tardigrade [[records]]', 'tag_icon': 'star', 'columns': ['where', 'how long'],
             'rows': [{'cells': ['frozen', '30 years'], 'claims': ['c1']}, {'cells': ['open space', '10 days'], 'claims': ['c1']}]}
        self.assertEqual(validate_spec(s, CL2)[0], [])
        self.assertTrue(validate_spec({**s, 'rows': [{'cells': ['frozen', '99 years'], 'claims': ['c1']}]}, CL2)[0])
        self.assertTrue(validate_spec({**s, 'rows': [{'cells': ['frozen'], 'claims': ['c1']}]}, CL2)[0])  # wrong cell count
        self.assertTrue(validate_spec({**s, 'rows': [{'cells': ['frozen', '30 years'], 'claims': []}]}, CL2)[0])

    def test_checklist(self):
        s = {'template': 'checklist', 'title': 'How it [[survives]]', 'tag_icon': 'shield',
             'items': [{'icon': 'snowflake', 'text': 'curl into a tun', 'claims': ['c2']}, {'icon': 'drop', 'text': 'lose 97 percent water', 'claims': ['c2']}]}
        self.assertEqual(validate_spec(s, CL2)[0], [])
        self.assertTrue(validate_spec({**s, 'items': s['items'][:1]}, CL2)[0])          # needs 2 items
        self.assertTrue(validate_spec({**s, 'items': [{'icon': 'rocket', 'text': 'x', 'claims': ['c2']}] + s['items']}, CL2)[0])

    def test_envelope(self):
        s = {'template': 'envelope', 'title': 'Space could not [[kill]] it', 'tag_icon': 'warning', 'stamp': 'HARD TO KILL',
             'label': 'expert advice from space', 'stamp_claims': ['c3'], 'characters': ['paw-print', 'shield']}
        self.assertEqual(validate_spec(s, CL2)[0], [])
        self.assertTrue(validate_spec({**s, 'characters': ['paw-print']}, CL2)[0])      # needs two
        self.assertTrue(validate_spec({**s, 'stamp': 'THIS STAMP IS FAR TOO LONG'}, CL2)[0])
