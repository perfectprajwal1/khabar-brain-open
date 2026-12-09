import sys,os,unittest
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','scripts'))
from make_caption import topic_tags
class T(unittest.TestCase):
    def test_no_filler_tags(self):
        t=topic_tags('It is possible that the ring could be debris from the impact of a very small moon')
        self.assertNotIn('#possible',t);self.assertNotIn('#could',t)
        self.assertIn('#ring',t);self.assertIn('#debris',t)
if __name__=='__main__':unittest.main()


def test_fragment_topic_contributes_no_hashtags(tmp_path):
    import json
    from make_caption import main
    story = tmp_path / 'new-story'
    story.mkdir()
    (story / 'script.json').write_text(json.dumps({'lines': [
        {'role': 'hook', 'text': 'At a spreading center, basaltic magma rises.', 'claims': ['c1']}]}))
    (story / 'research.json').write_text(json.dumps({
        'topic': 'This results in broadly evident "stripes" from which the past magnetic field',
        'claims': []}))
    sys.argv = ['make_caption', str(story)]
    main()
    caption = (story / 'caption_post.txt').read_text()
    for junk in ('#results', '#broadly', '#evident', '#stripes'):
        assert junk not in caption
    assert '#khabarminute' in caption and '#facts' in caption


def test_a_clean_topic_still_gives_topic_hashtags(tmp_path):
    import json
    from make_caption import main
    story = tmp_path / 'new-story'
    story.mkdir()
    (story / 'script.json').write_text(json.dumps({'lines': [
        {'role': 'hook', 'text': 'Seafloor stripes record magnetic flips.', 'claims': ['c1']}]}))
    (story / 'research.json').write_text(json.dumps({'topic': 'Seafloor stripes record magnetic flips', 'claims': []}))
    sys.argv = ['make_caption', str(story)]
    main()
    assert '#seafloor' in (story / 'caption_post.txt').read_text()
