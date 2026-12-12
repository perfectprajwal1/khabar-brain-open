"""The mining stage: whole sentences as propositions, not the longest token run two pages happen to share.

Measured 2026-12-12 on the RPP convention story both publishers carried: build_ledger() returned two claims and both
were noun phrases (a party name, a job title), so the body-supply check refused a story that carries a dozen
propositions. These tests hold the repair in place: two pages wording the same event differently still yield one
claim per sentence, every claim still carries two publishers, and the production gate still accepts the ledger.
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'scripts'))
sys.path.insert(0, str(HERE.parent / 'validator'))
# No import-time environment changes: pytest imports every test module in one process, and setting KB_NEWS_PATH /
# KB_EVIDENCE_LANE here would decide the path and the lane for unrelated tests (measured: five failures in
# test_fact_rules_paths and test_paraphrase_evidence). The lane and the path are passed in explicitly below.

import news_claims as nc  # noqa: E402
import topic_supply as ts  # noqa: E402
from two_step_script import validate_ledger  # noqa: E402

TOPIC = 'राप्रपाको आठौँ महाधिवेशन भोलिदेखि'

# check_fact trusts a page only when it can see real text on it, and its floor is 500 characters. Neutral filler
# carrying no topic stem, so it can never be mined as a proposition of this story.
PAD = ('यो अनुच्छेद परीक्षणका लागि राखिएको सामान्य पाठ हो र यसमा कुनै समाचार तथ्य छैन । ' * 6)

A = {'publisher': 'Publisher A', 'url': 'https://www.onlinekhabar.com/2026/12/0000001/story',
     'text': PAD + ' ' + (
         'राप्रपाको आठौँ महाधिवेशन भोलिदेखि – Publisher A '
         'राप्रपाको आठौँ महाधिवेशन भोलिदेखि काठमाडौंमा सुरु हुँदैछ । '
         'महाधिवेशनको उद्घाटन खुलामञ्चमा हुनेछ । '
         'महाधिवेशनमा देशभरका प्रतिनिधि सहभागी हुनेछन् । '
         'महाधिवेशनले नयाँ नेतृत्व चयन गर्नेछ । '
         'महाधिवेशनपछि पार्टीको नयाँ कार्यसमिति बन्नेछ । ') + PAD}

B = {'publisher': 'Publisher B', 'url': 'https://www.setopati.com/social/000001',
     'text': PAD + ' ' + (
         'राष्ट्रिय प्रजातन्त्र पार्टीको महाधिवेशन भोलिदेखि काठमाडौंमा सुरु हुनेछ । '
         'खुलामञ्चमा महाधिवेशनको उद्घाटन हुने जनाइएको छ । '
         'देशभरका प्रतिनिधि महाधिवेशनमा सहभागी हुने पार्टीले जनाएको छ । '
         'नयाँ नेतृत्व चयन महाधिवेशनले गर्नेछ भन्ने स्पष्ट छ । '
         'पार्टीको नयाँ कार्यसमिति महाधिवेशनपछि बन्नेछ भन्ने कुरा पनि तय भएको छ । ') + PAD}


def test_mining_finds_one_proposition_per_sentence():
    ledger = nc.mine_ledger(TOPIC, [A, B], lane='paraphrase')
    assert len(ledger['claims']) >= 4, ledger.get('refused') or [c['text'] for c in ledger['claims']]
    # the same two pages under the old rule: the shared spans, not the propositions
    assert len(nc.build_ledger(TOPIC, A, B)['claims']) < len(ledger['claims'])


def test_every_mined_claim_carries_two_publishers():
    for c in nc.mine_ledger(TOPIC, [A, B], lane='paraphrase')['claims']:
        orgs = {s['publisher'] for s in c['sources']}
        assert orgs == {'Publisher A', 'Publisher B'}, (c['text'], orgs)
        assert all(s['quote'] for s in c['sources'])


def test_mined_ledger_passes_the_production_gate():
    ledger = nc.mine_ledger(TOPIC, [A, B], lane='paraphrase')
    errors = validate_ledger({'topic': TOPIC, 'claims': ledger['claims']}, [A, B], paraphrase=True, path='news')
    assert errors == [], errors


def test_page_furniture_is_not_a_proposition():
    texts = [c['text'] for c in nc.mine_ledger(TOPIC, [A, B], lane='paraphrase')['claims']]
    assert not any('Publisher A' in t for t in texts), texts
    assert nc.is_chrome('राप्रपाको आठौँ महाधिवेशन भोलिदेखि – Publisher A', 'Publisher A')
    assert not nc.is_chrome('महाधिवेशनले नयाँ नेतृत्व चयन गर्नेछ ।', 'Publisher A')


def test_a_near_copy_is_not_a_second_source():
    """The gate refuses two sources wording a claim almost identically, so mining must not offer one."""
    copy_b = dict(B, text=A['text'])
    ledger = nc.mine_ledger(TOPIC, [A, copy_b], lane='paraphrase')
    assert ledger['claims'] == [], [c['text'] for c in ledger['claims']]


def test_two_propositions_are_still_refused_on_the_news_path():
    """Four is the floor, and a story that yields two is refused rather than padded - mining does not change that."""
    thin_a = dict(A, text=PAD + ' महाधिवेशन भोलिदेखि सुरु हुँदैछ । ' + PAD)
    thin_b = dict(B, text=PAD + ' महाधिवेशन भोलिदेखि सुरु हुनेछ । ' + PAD)
    ledger = nc.mine_ledger(TOPIC, [thin_a, thin_b], lane='paraphrase')
    assert len(ledger['claims']) <= 2
    ok, reason = ts.can_support(ledger, 'ne', path='news')
    assert not ok and 'body needs 4' in reason, reason


def test_one_publisher_is_not_enough():
    ledger = nc.mine_ledger(TOPIC, [A], lane='paraphrase')
    assert ledger['claims'] == [] and 'two independent publishers' in ledger['refused']


def test_ratopati_is_an_approved_publisher_and_a_feed():
    """main's 2026-12-12 yes. The approved list, the feed list and the decision line move together, so removing one
    reminds you to remove the others."""
    import decisions
    import fact_rules
    import news_feed
    assert 'ratopati.com' in fact_rules.NEWS_APPROVED_PUBLISHERS
    assert any('ratopati.com' in f[1] for f in news_feed.FEEDS)
    assert 'ratopati.com' in decisions.NEWS_PUBLISHERS_2026_12_12


def test_the_lowercase_rule_cannot_read_devanagari():
    """Run 48934450301: the writer's M02 gate reported every Nepali line as "starts mid-thought (lowercase ...)".
    Devanagari has no case, so 'ग'.isupper() is False and the rule fired on all five. The rule still holds for Latin."""
    import readability
    lines = [{'n': 2, 'text': 'गृहमन्त्री सुधन गुरुङ वीर अस्पताल भर्ना भएका छन् ।'},
             {'n': 3, 'text': 'शुक्रबार उनी वीर अस्पताल भर्ना भएका हुन् ।'}]
    errs = readability.line_errors(lines)
    assert not [e for e in errs if 'mid-thought' in e], errs
    latin = [{'n': 2, 'text': 'the minister was admitted on Friday.'}]
    assert any('mid-thought' in e for e in readability.line_errors(latin))


def test_a_headline_glued_to_the_site_nav_is_not_a_proposition():
    """Run 48935115962: the miner took ratopati's title line plus the site's nav strip as a proposition, and the run's
    own fetch of the page did not carry it, so evidence refused three quotes. It is furniture, not a sentence."""
    glued = ("कुकुरले टोकेको ठाउँमा संक्रमण भएपछि गृहमन्त्री गुरुङ वीर अस्पताल भर्ना | Nepal's first 24-hour updated "
             "news portal - Ratopati देउवा कांग्रेसको महाधिवेशन : उपसभापतिमा एनपी साउद")
    assert nc.is_chrome(glued, 'Ratopati')
    assert nc.is_chrome(glued, 'Publisher A', TOPIC)          # the site name alone is enough, whatever the publisher
    clean = 'महाधिवेशनले नयाँ नेतृत्व चयन गर्नेछ ।'
    assert not nc.is_chrome(clean, 'Publisher A', TOPIC)


def test_a_claim_that_cannot_be_found_twice_is_not_a_claim():
    """The pack is built from one fetch and the run checks the quote against its own. A sentence only one of the two
    fetches produced must not become a claim."""
    first = nc.mine_ledger(TOPIC, [A, B], lane='paraphrase')
    assert first['claims'], first.get('refused')
    verify = {A['url']: A['text'], B['url']: B['text']}
    same = nc.mine_ledger(TOPIC, [A, B], lane='paraphrase', verify=verify)
    assert len(same['claims']) == len(first['claims'])
    # now a second fetch that lost one page's body: every claim that rested on it goes
    thin = dict(verify)
    thin[A['url']] = PAD
    fewer = nc.mine_ledger(TOPIC, [A, B], lane='paraphrase', verify=thin)
    assert len(fewer['claims']) < len(same['claims']), [c['text'] for c in fewer['claims']]
    for c in fewer['claims']:
        assert all(s['url'] != A['url'] for s in c['sources']), c['text']


def test_another_story_headline_from_the_nav_is_not_a_proposition():
    """Run 48936343088: the miner took a related-article headline off ratopati's nav strip as a proposition about the
    Home Minister. A page's nav is made of today's other headlines, so a sentence that IS one of them is a link."""
    nav = 'पिउँदिन भन्दाभन्दै पिलायो साथीले गीतमा वकिलको डान्स भाइरल'
    titles = [nav, 'सिरहामा हवाई फायर गरी गाँजासहित पूर्ववडाध्यक्ष पक्राउ']
    assert nc._is_another_headline(nav, titles)
    assert not nc._is_another_headline('महाधिवेशनले नयाँ नेतृत्व चयन गर्नेछ ।', titles)
    a = dict(A, text=A['text'] + ' ' + nav + ' ।')
    b = dict(B, text=B['text'] + ' ' + nav + ' ।')
    with_titles = nc.mine_ledger(TOPIC, [a, b], lane='paraphrase', other_titles=titles)
    assert not any(nav[:20] in c['text'] for c in with_titles['claims'])


def test_the_second_publishers_quote_is_not_a_nav_line_either():
    """Run 48937209472: the claim was fine, but the SECOND source's quote was the site's own title line off its nav,
    and the gate could not find it in the article. The furniture filter has to cover the partner quote too."""
    nav_b = dict(B, text=PAD + ' ' + (
        "गत्लाङका घरमा जस्तापाता छाना, पुरानो रूप फेरियो | Nepal's first 24-hour updated news portal - Ratopati "
        'देउवा कांग्रेसको महाधिवेशन : उपसभापतिमा एनपी साउद ') + PAD)
    ledger = nc.mine_ledger(TOPIC, [A, nav_b], lane='paraphrase')
    for c in ledger['claims']:
        for s in c['sources']:
            assert 'Nepal' not in s['quote'] and 'Ratopati' not in s['quote'], s['quote']
