import sys,os,unittest
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','scripts'))
import edge_glue as g

class GlueCapital(unittest.TestCase):
    def test_no_but_the(self):
        lines=[{'role':'body','claims':['c1'],'text':'The rings of Jupiter are faint.'} for _ in range(3)]
        g.decorate(lines,topic='')
        for l in lines: self.assertNotIn('The ',l['text'].split(' ',1)[0:1][0]+' ' if l['text'].startswith('But ') else 'x')
        for l in lines: self.assertFalse(l['text'].startswith(('But The','And The','So, The','Now, The')))
    def test_strip_restores_exactly(self):
        for gl in g.GLUE_START:
            t=gl+' the rings of Jupiter are faint.'
            self.assertEqual(g.strip_edge_glue(t),'The rings of Jupiter are faint.')
        self.assertEqual(g.strip_edge_glue('But NASA found it.'),'NASA found it.')
    def test_roundtrip(self):
        for seed in ('a','b','c','d','e','f'):
            lines=[{'role':'body','claims':['c1'],'text':'It is possible that rings exist.'} for _ in range(3)]
            g.decorate(lines,topic=seed)
            for l in lines: self.assertEqual(g.strip_edge_glue(l['text']).rstrip('.').split(',')[0][:2],'It')
if __name__=='__main__':unittest.main()
