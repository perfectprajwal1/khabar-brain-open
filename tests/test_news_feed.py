"""The news supply: RSS in, one story out, and never a story with only one publisher.

pk 2026-12-12: the chain has to pick today's news itself on free tiers. These tests use the feed shape the three
outlets actually return (checked live: BBC Nepali 20 items, Onlinekhabar 55, Kathmandu Post 40) and no network.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import news_feed as nf

FEED = """<?xml version="1.0"?><rss><channel>
<item><title><![CDATA[निष्क्रिय खाताको करिब २० अर्ब राज्यकोषमा जाने बाटो खुला]]></title>
<description><![CDATA[<p>राष्ट्र बैंकले निष्क्रिय खाताबारे नयाँ व्यवस्था गरेको छ ।</p>]]></description>
<link>https://www.bbc.com/nepali/articles/aaa</link><pubDate>Fri, 11 Dec 2026 03:00:00 GMT</pubDate></item>
<item><title>एयरबसका विमानमा ककपिट स्विचको समस्या</title><link>https://www.bbc.com/nepali/articles/bbb</link></item>
</channel></rss>"""


class ParseTests(unittest.TestCase):
    def test_titles_summaries_and_links_come_from_the_feed(self):
        items = nf.parse_feed(FEED, 'BBC Nepali')
        assert len(items) == 2
        assert items[0]['publisher'] == 'BBC Nepali'
        assert items[0]['title'].startswith('निष्क्रिय खाताको')
        assert '<p>' not in items[0]['summary']
        assert items[0]['url'] == 'https://www.bbc.com/nepali/articles/aaa'

    def test_an_item_without_a_link_is_skipped(self):
        assert len(nf.parse_feed('<rss><item><title>x</title></item></rss>', 'P')) == 0


class SameStoryTests(unittest.TestCase):
    A = {'title': 'इजरेलमा गादी आइजन्कोट नयाँ प्रधानमन्त्री, नेतन्याहूले गरे घोषणा'}
    B = {'title': 'इजरायलका नयाँ प्रधानमन्त्री गादी आइजेनकोटसामु कस्ता चुनौती छन्'}

    def test_two_outlets_on_one_event_match(self):
        assert nf.same_story(self.A, self.B)

    def test_unrelated_titles_do_not_match(self):
        assert not nf.same_story(self.A, {'title': 'कैलालीमा मोटरसाइकल दुर्घटना हुँदा चालकको मृत्यु'})

    def test_an_empty_title_never_matches(self):
        assert not nf.same_story({'title': ''}, self.A)


class PickTests(unittest.TestCase):
    def test_a_two_publisher_story_is_chosen(self):
        items = [{'publisher': 'BBC Nepali', 'title': 'निष्क्रिय खाताको करिब २० अर्ब राज्यकोषमा जाने बाटो खुला',
                  'url': 'u1'},
                 {'publisher': 'Onlinekhabar', 'title': 'निष्क्रिय खाताको २० अर्ब राज्यकोषमा जाने बाटो खुला',
                  'url': 'u2'},
                 {'publisher': 'BBC Nepali', 'title': 'कैलालीमा मोटरसाइकल दुर्घटना हुँदा चालकको मृत्यु', 'url': 'u3'}]
        story = nf.pick(items)
        assert story['single_source'] is False
        assert story['second']['publisher'] == 'Onlinekhabar'

    def test_a_single_source_story_is_flagged_not_offered_as_ready(self):
        items = [{'publisher': 'BBC Nepali', 'title': 'कैलालीमा मोटरसाइकल दुर्घटना हुँदा चालकको मृत्यु', 'url': 'u3'}]
        story = nf.pick(items)
        assert story['single_source'] is True and story['second'] is None

    def test_a_used_title_is_skipped(self):
        items = [{'publisher': 'A', 'title': 'निष्क्रिय खाताको २० अर्ब राज्यकोषमा जाने बाटो खुला', 'url': 'u1'},
                 {'publisher': 'B', 'title': 'निष्क्रिय खाताको २० अर्ब राज्यकोषमा जाने बाटो खुला', 'url': 'u2'}]
        assert nf.pick(items, skip_titles=('निष्क्रिय खाताको २० अर्ब राज्यकोषमा जाने बाटो खुला',)) is None


class BodyTests(unittest.TestCase):
    def test_navigation_and_scripts_are_dropped(self):
        page = ('<html><script>var x=1</script><nav>होमपेज समाचार</nav>'
                '<p>' + 'राष्ट्र बैंकले निष्क्रिय खाताबारे नयाँ व्यवस्था गरेको छ र यो व्यवस्था आजैदेखि लागू हुनेछ ।' * 2 + '</p></html>')
        text = nf.body_text(page)
        assert 'var x' not in text
        assert 'राष्ट्र बैंकले' in text

    def test_a_quote_from_the_page_is_findable_verbatim(self):
        sentence = 'राष्ट्र बैंकले निष्क्रिय खाताबारे नयाँ व्यवस्था गरेको छ र यो व्यवस्था आजैदेखि लागू हुनेछ ।'
        page = '<html><body><p>' + sentence + ' अर्को वाक्य पनि यही अनुच्छेदमा छ र यो लामो छ ।</p></body></html>'
        assert sentence in nf.body_text(page)


if __name__ == '__main__':
    unittest.main()
