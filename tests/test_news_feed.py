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


class RankingTests(unittest.TestCase):
    """This channel's business first: Nepal, then a viewer's own money, health, travel, prices or rights."""

    NEPAL_MONEY = {'publisher': 'A', 'title': 'निष्क्रिय खाताको करिब २० अर्ब रुपैयाँ राज्यकोषमा जाने बाटो खुला',
                   'summary': 'राष्ट्र बैंकको नयाँ व्यवस्था', 'url': 'u1', 'published': 'Fri, 11 Dec 2026 03:00:00 GMT'}
    WORLD = {'publisher': 'B', 'title': 'इजरेलमा गादी आइजन्कोट नयाँ प्रधानमन्त्री, नेतन्याहूले गरे घोषणा',
             'summary': 'इजरेलका पूर्वसैन्य प्रमुख', 'url': 'u2', 'published': 'Fri, 11 Dec 2026 12:00:00 GMT'}

    def test_a_nepal_money_story_outranks_a_newer_world_story(self):
        assert nf.rank_score(self.NEPAL_MONEY) > nf.rank_score(self.WORLD)

    def test_a_foreign_story_that_uses_life_words_never_outranks_a_nepal_story(self):
        # the real case: a Maldives cyclone story used नागरिक and विपद् and ranked above Nepali money stories
        cyclone = {'title': 'समुद्री आँधीका कारण माल्दिभ्समा राष्ट्रिय विपद् घोषणा',
                   'summary': 'चार हजारभन्दा बढी नागरिक अस्थायी आश्रयस्थलमा'}
        nepal_plain = {'title': 'काठमाडौंमा आज बिदा', 'summary': ''}
        assert nf.rank_score(nepal_plain) > nf.rank_score(cyclone)

    def test_recency_breaks_ties_inside_a_rank_only(self):
        a = dict(self.WORLD, publisher='A', url='ua', published='Fri, 11 Dec 2026 03:00:00 GMT')
        b = dict(self.WORLD, publisher='B', url='ub', published='Fri, 11 Dec 2026 12:00:00 GMT')
        # same words in both titles, so they are the same story to the matcher; recency picks the newer one
        story = nf.pick([a, b])
        assert story['url'] == 'ub'

    def test_the_ranking_picks_the_nepal_story_even_when_the_world_story_is_newer(self):
        second = dict(self.NEPAL_MONEY, publisher='B', url='u1b')
        world2 = dict(self.WORLD, publisher='A', url='u2b')
        story = nf.pick([self.WORLD, world2, self.NEPAL_MONEY, second])
        assert story['title'].startswith('निष्क्रिय खाताको')
        assert story['single_source'] is False

    def test_the_top_ranked_story_without_a_second_source_drops_to_the_next(self):
        world2 = dict(self.WORLD, publisher='A', url='u2b')
        # the Nepal story is alone, the world story has two publishers: the rule drops to the next rank
        story = nf.pick([self.NEPAL_MONEY, self.WORLD, world2])
        assert story['single_source'] is False
        assert story['title'].startswith('इजरेलमा')
