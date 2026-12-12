import json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import talking_pass_ne as tp


def lines():
    return [{'n': 1, 'text': 'नेपालमा बिजुलीको मूल्य किन बर्सेनि बढ्छ भनेर तपाईंलाई कहिल्यै लागेको छ', 'claims': []},
            {'n': 2, 'text': 'आज म तपाईंलाई एउटा यस्तो कुरा सुनाउँछु जुन सुनेपछि तपाईं अचम्ममा पर्नुहुनेछ', 'claims': []}]


class Frozen(unittest.TestCase):
    def test_approved_lines_are_never_sent_to_the_model(self):
        calls = []

        def run(role, prompt, temperature=0.0):
            calls.append(prompt)
            raise AssertionError('the model must not be called when every line is approved')

        approved = {'1': 'नेपालमा मूल्य किन बढ्छ?', '2': 'दर हरेक वर्ष फेरिन्छ।'}
        reel = [{'n': 1, 'text': approved['1'], 'claims': []}, {'n': 2, 'text': approved['2'], 'claims': []}]
        out, report = tp.talk(reel, run, approved=approved)
        self.assertEqual(calls, [])
        self.assertEqual([l['text'] for l in out], [approved['1'], approved['2']])
        self.assertEqual([r['kept'] for r in report], ['frozen', 'frozen'])

    def test_only_unapproved_lines_go_to_the_model(self):
        seen = {}

        def run(role, prompt, temperature=0.0):
            seen['prompt'] = prompt
            return {'lines': [{'n': 2, 'text': 'दर हरेक वर्ष फेरिन्छ।', 'claims': []}]}, {'provider': 'fake'}

        approved = {'1': 'नेपालमा मूल्य किन बढ्छ?'}
        reel = lines()
        reel[0]['text'] = approved['1']
        out, report = tp.talk(reel, run, approved=approved)
        self.assertIn('अचम्ममा पर्नुहुनेछ', seen['prompt'])           # the line that needs work is in the prompt
        self.assertNotIn('कहिल्यै लागेको छ', seen['prompt'])          # the approved line is not in the prompt
        self.assertNotIn('नेपालमा मूल्य किन बढ्छ?', seen['prompt'])   # nor its approved text
        self.assertEqual(out[0]['text'], 'नेपालमा मूल्य किन बढ्छ?')   # frozen text survives untouched
        self.assertEqual(report[0]['kept'], 'frozen')


class RegisterDebt(unittest.TestCase):
    def test_frozen_line_that_trips_a_rule_is_reported_not_blocked(self):
        rep = [{'n': 1, 'kept': 'frozen', 'text': 'यो नियमले खर्च निर्धारण गर्छ।'},
               {'n': 2, 'kept': 'frozen', 'text': 'तपाईंको घरमा यस्तै छ?'},
               {'n': 3, 'kept': 'rewritten', 'text': 'यो नियमले खर्च निर्धारण गर्छ।'}]
        debt = tp.register_debt(rep)
        self.assertEqual(len(debt), 1)                 # only the frozen line, and it is named
        self.assertIn('line 1', debt[0])
        self.assertIn('officialese', debt[0])
        self.assertTrue(all('line 3' not in d for d in debt))   # a rewritten line is the pass's own problem


class Register(unittest.TestCase):
    def test_officialese_shapes_main_flagged(self):
        self.assertTrue(tp.blocking_hits('यो नियमले खर्च निर्धारण गर्छ।'))
        self.assertTrue(tp.blocking_hits('बिल धेरै मात्रामा बढेर आउँछ।'))

    def test_promised_reaction_is_blocking(self):
        for text in ('यो सुनेर तपाईं पक्कै दङ्ग पर्नुहुन्छ।', 'तपाईं अचम्ममा पर्नुहुन्छ।',
                     'धेरै परिवार छक्क पर्छन्।', 'यसले तपाईंलाई अचम्म लाग्नेछ।'):
            self.assertIn('register', ' '.join(tp.blocking_hits(text)), text)

    def test_plain_spoken_nepali_passes(self):
        self.assertEqual(tp.blocking_hits('तपाईंको घरमा यस्तै छ?'), [])


class NumberWords(unittest.TestCase):
    def test_verb_and_article_are_not_numbers(self):
        # 'छ' is the verb "is" and 'एक' is the indefinite article; counting them rejected good rewrites
        self.assertEqual(tp.number_words('आज म एउटा कुरा सुनाउँछु।'), [])
        self.assertEqual(tp.number_words('नेपालमा हरेक वर्ष मूल्य बढ्छ।'), [])
        self.assertEqual(tp.number_words('दर १५ प्रतिशत बढ्यो।'), ['प्रतिशत'])


if __name__ == '__main__':
    unittest.main()
