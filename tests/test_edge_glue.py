import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import edge_glue
from edge_glue import decorate, strip_edge_glue, GLUE_START, GLUE_END


def _lines(texts):
    return [{'n': i + 1, 'text': t, 'claims': ['c1'], 'emotion': 'curious',
             'role': r} for i, (r, t) in enumerate(texts)]


class StripTests(unittest.TestCase):
    def test_round_trip_every_whitelist_piece(self):
        core = 'The silica deposition that takes place.'
        for g in GLUE_START:
            self.assertEqual(strip_edge_glue(g + ' ' + core), core)
        for g in GLUE_END:
            self.assertEqual(strip_edge_glue(core[:-1] + ', ' + g), core)
    def test_plain_line_untouched(self):
        t = 'Much of the sequencing of diatom genes comes from the search'
        self.assertEqual(strip_edge_glue(t), t)

class DecorateTests(unittest.TestCase):
    BASE = [('hook', 'What is silica uptake for?'),
            ('body', 'Much of the sequencing of diatom genes comes from the search.'),
            ('body', 'The deposition takes place in the frustule.'),
            ('rehook', "But that's not the full story."),
            ('body', 'Diatoms are important industrial resources for polishing.'),
            ('body', 'Their shells are used for fine polishing and liquid filtration.'),
            ('takeaway', 'What should we explain next? Comment below.')]
    def test_body_only_and_never_adjacent(self):
        ls = _lines(self.BASE)
        decorate(ls, topic='diatom')
        glued = [i for i, l in enumerate(ls) if l['text'] != self.BASE[i][1]]
        for i in glued:
            self.assertEqual(ls[i]['role'], 'body')
            self.assertNotIn(i - 1, glued)
            self.assertNotIn(i + 1, glued)
    def test_core_stays_verbatim(self):
        ls = _lines(self.BASE)
        decorate(ls, topic='diatom')
        for i, l in enumerate(ls):
            if l['text'] != self.BASE[i][1]:   # a line glue touched
                self.assertEqual(strip_edge_glue(l['text']), self.BASE[i][1])
            else:                              # a line glue left alone
                self.assertEqual(l['text'], self.BASE[i][1])
    def test_breath_cap_never_broken(self):
        base = list(self.BASE)
        base[1] = ('body', 'one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen.')
        ls = _lines(base)
        decorate(ls, topic='diatom')
        for l in ls:
            self.assertLessEqual(len(l['text'].split()), 15)
    def test_word_cap_never_broken(self):
        # 93 words total: only glue that fits under 95 may land.
        base = [('hook', 'What is it for?')]
        base += [('body', 'w%d %s.' % (i, ' '.join(['word'] * 12))) for i in range(6)]
        base += [('takeaway', 'What should we explain next? Comment below.')]
        ls = _lines(base)
        decorate(ls, topic='x')
        self.assertLessEqual(sum(len(l['text'].split()) for l in ls), 95)
    def test_deterministic_per_topic(self):
        a = decorate(_lines(self.BASE), topic='diatom')
        b = decorate(_lines(self.BASE), topic='diatom')
        self.assertEqual([l['text'] for l in a], [l['text'] for l in b])

class DriftToleranceTests(unittest.TestCase):
    def test_glued_line_passes_check_lines(self):
        import content_drift
        claims = [{'id': 'c1', 'text': 'The deposition takes place in the frustule.', 'sources': []}]
        ls = _lines([('body', 'The deposition takes place in the frustule.')])
        decorate(ls, topic='diatom')
        if ls[0]['text'] != 'The deposition takes place in the frustule.':
            self.assertEqual(content_drift.check_lines(ls, claims), [])

if __name__ == '__main__':
    unittest.main()
