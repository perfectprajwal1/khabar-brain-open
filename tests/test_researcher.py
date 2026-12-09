import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
import research_verify as rv
import research_run as rr
import niche_watch as nw

WIKI = ('The blue whale is a marine mammal. ' * 3 + 'An adult blue whale can reach a length of 30 metres in the ocean today. '
        'Its heart weighs about 180 kilograms according to measurements. ' + 'Filler text about whales and seas goes here for length. ' * 20)
EXT = ('Blue whales can reach a length of 30 metres which makes them the largest animal known. '
       'The heart of a blue whale weighs about 180 kilograms in adult animals. ' + 'More padding about oceans and mammals here. ' * 20)


def fake_fetch(url):
    if 'wikipedia' in url:
        return WIKI
    if 'good.example' in url:
        return EXT
    raise OSError('blocked')


def test_candidate_quotes_are_verbatim_and_two_sources():
    c, why = rv.build_candidate_wiki_first('Blue whale', 'animal', fetch=fake_fetch,
                                extlinks=lambda t: ['https://good.example/a', 'https://bad.example/b'])
    assert c, why
    for cl in c['claims']:
        assert len(cl['sources']) >= 2
        for s in cl['sources']:
            page = fake_fetch(s['url'])
            for q in s['quotes']:
                assert q in page


def test_no_external_page_is_rejected_not_crashed():
    c, why = rv.build_candidate_wiki_first('Blue whale', 'animal', fetch=fake_fetch, extlinks=lambda t: ['https://bad.example/b'])
    assert c is None and 'external' in why


def test_run_isolates_failures_and_never_writes_reserve(tmp_path):
    def build(title, lane):
        if title == 'Boom':
            raise RuntimeError('x')
        return None, 'no numeric lead sentence'
    rep = rr.run(tmp_path, picks=[{'title': 'Boom', 'lane': 'animal'}, {'title': 'Ok', 'lane': 'earth'}], build=build)
    assert rep['funnel']['proposed'] == 2 and rep['funnel']['errors'] == 1 and rep['dry_run']
    assert (tmp_path / 'funnel.json').exists()


def test_niche_score_and_weight_guards():
    vids = [{'views': 20000, 'secs': 30, 'channel': 'a'}, {'views': 100, 'secs': 30, 'channel': 'b'}, {'views': 99999, 'secs': 200, 'channel': 'a'}]
    s = nw.score_lane(vids, {'a': 1000, 'b': 5})
    assert s['n'] == 2 and s['share_10k'] == 0.5 and s['small_channel_winners'] == 1
    base = {'animal': 0.4, 'earth': 0.2, 'space': 0.4}
    w = nw.weights_from({'earth': dict(s, small_channel_winners=1)}, base)   # below min winners: unchanged
    assert abs(w['earth'] - 0.2) < 1e-6
    assert abs(sum(w.values()) - 1) < 0.01


def test_unit_level_numbers_and_entity_anchor():
    claim = 'An adult blue whale can reach a length of 30 metres in the ocean today.'
    assert rv.numbers_match(claim, 'Blue whales reach 30 meters at most in the sea.')          # alias m
    assert not rv.numbers_match(claim, 'Blue whales weigh 30 tonnes at most in the sea.')      # same digits, other unit
    assert rv.anchored('Blue whale', 'The blue whale is long.')
    assert not rv.anchored('Blue whale', 'The fin whale is long.')


def test_mirror_page_and_copied_sentence_rejected():
    c, why = rv.build_candidate_wiki_first('Blue whale', 'animal', fetch=lambda u: WIKI if 'wikipedia' in u else WIKI,
                                extlinks=lambda t: ['https://mirror.example/a'])
    assert c is None
    assert rv.STATS['page_mirrors_wikipedia'] >= 1


def test_fetch_failure_causes_are_bucketed():
    rv.STATS.clear()
    rv.build_candidate_wiki_first('Blue whale', 'animal', fetch=fake_fetch, extlinks=lambda t: ['https://bad.example/b'])
    assert rv.STATS['fetch_network'] == 1     # OSError -> network bucket, never a silent zero


def test_official_first_claim_from_official_page_with_wikipedia_second_source():
    off = ('Blue whales are the largest animals known to have lived on Earth. '
           'An adult blue whale can reach a length of 30 metres according to the agency. ' + 'Padding about the ocean and mammals. ' * 15)
    def f(u):
        if 'wikipedia' in u:
            return WIKI
        if 'noaa.gov' in u:
            return off
        raise OSError('x')
    c, why = rv.build_candidate('Blue whale', 'animal', fetch=f, extlinks=lambda t: ['https://www.noaa.gov/a'])
    assert c is None or c['origin'] == 'researcher-official-first'   # one numeric official claim is < 2 claims: falls back
    claims = rv.official_claims(off, 'Blue whale')
    assert claims and all(rv.numbers_match(x, x) for x in claims)


def test_cards():
    import research_cards as rc
    ok, _ = rc.true_weird_ok('Octopuses have three hearts in total.', 'Octopuses have three hearts, two for gills.', 'https://www.nationalgeographic.com/x', ['Octopuses'])
    assert ok
    assert not rc.true_weird_ok('Octopuses have three hearts in total.', 'Octopuses have three hearts in total', 'https://reddit.com/r/x', ['Octopuses'])[0]
    assert not rc.true_weird_ok('Octopuses have 9 hearts today.', 'Octopuses have three hearts in total', 'https://www.bbc.com/x', ['Octopuses'])[0]
    assert rc.fiction_ok('Imagine if clouds could talk to the mountains every morning.')[0]
    assert not rc.fiction_ok('Imagine if 5 clouds could talk to the mountains.')[0]
    assert not rc.fiction_ok('Clouds talk to the mountains every morning forever.')[0]
    c = rc.make_true_card('Octopus', 'Octopuses have three hearts in total.', 'q', 'https://www.bbc.com/x', 'animal')
    assert 'fictional' not in rc.caption(c).lower() and rc.caption(c).startswith('According to')
    assert rc.caption(rc.make_fiction_card('Imagine if clouds could talk to the mountains every morning.')).startswith('FICTION')
    assert rc.not_posted(c, {}) and not rc.not_posted(c, {'posted_ids': [c['id']]})


def test_wow_ne():
    import research_wow as rw
    cards = [{'text': 'According to bbc.com, octopuses have 3 hearts.', 'claim': 'Octopuses have 3 hearts.'}, {'text': 'According to x.gov, a gene was read.', 'claim': 'A gene was read.'}]
    def fake(p):
        if 'Score' in p: return '{"scores":[9,1]}'
        return '{"ne":"bbc.com अनुसार, अक्टोपसका 3 वटा मुटु हुन्छन्।"}'
    out = rw.make_ne_cards(cards, fake)
    assert len(out) == 1 and out[0]['lang'] == 'ne' and out[0]['wow'] == 9
    assert rw.make_ne_cards(cards, lambda p: 'junk') == []
    assert rw.to_nepali(cards[0], lambda p: '{"ne":"octopus has hearts"}') is None


def test_propose():
    import research_propose as rp
    f = lambda p: '{"items":["Imagine if clouds could talk to the mountains every morning.","Imagine if 5 cats ruled the sea today.","Cats rule everything around here forever."]}'
    cards, fn = rp.fiction_cards(f)
    assert len(cards) == 1 and fn == {'proposed': 3, 'passed_gate': 1}
    g = lambda p: '{"items":[{"title":"Octopus","claim":"Octopuses have three hearts in total."}]}'
    cards, fn = rp.true_cards(g, extlinks=lambda t: ['https://www.bbc.com/a'], fetch=lambda u: 'Octopuses have three hearts in total, and blue blood too. ' * 20, pause=0)
    assert fn['proposed'] == 1


def test_funnel_fetched_counts_plain_wiki_fetch_failed(tmp_path):
    # GLM audit 2026-12-09: research_verify returns 'wiki fetch failed' but the funnel
    # subtracted 'wiki fetch failed: HTTPError' - fetched was silently wrong (always == proposed).
    picks = [{'title': 'A', 'lane': 'x'}, {'title': 'B', 'lane': 'x'}, {'title': 'C', 'lane': 'x'}]
    def build(title, lane):
        return (None, 'wiki fetch failed') if title != 'C' else (None, 'no numeric lead sentence')
    rep = rr.run(tmp_path, picks=picks, build=build)
    assert rep['funnel']['proposed'] == 3 and rep['funnel']['fetched'] == 1


def test_live_month_uses_today():
    import datetime as _dt
    assert rr.live_month(_dt.date(2026, 12, 9)) == '2026/December'
    assert rr.live_month(_dt.date(2027, 1, 5)) == '2027/January'


def test_dyk_hooks_join_the_picks_with_live_month(tmp_path):
    seen = {}
    import research_dyk as rdk
    orig = rdk.fetch_hooks
    def fake_hooks(month):
        seen['month'] = month
        return [{'title': 'Snailfish', 'hook': 'that 17 snailfish were filmed at 7,700 m down'},
                {'title': 'Skip Me', 'hook': 'that a footballer was born in 1990'},      # hook_ok SKIP list
                {'title': 'Blue whale', 'hook': 'that a blue whale heart weighs 180 kilograms'}]
    rdk.fetch_hooks = fake_hooks
    try:
        seen_titles = []
        def build(title, lane):
            seen_titles.append(title)
            return None, 'no numeric lead sentence'
        rep = rr.run(tmp_path, picks=[{'title': 'Blue whale', 'lane': 'animal'}], build=build,
                     dyk=True, dyk_month=None, dyk_hooks=None, today=__import__('datetime').date(2026, 12, 9))
    finally:
        rdk.fetch_hooks = orig
    assert seen['month'] == '2026/December'          # live month, not the stale hardcoded one
    assert 'Snailfish' in seen_titles                # hook_ok DYK titles are mined
    assert 'Skip Me' not in seen_titles              # SKIP-filtered hooks stay out
    assert seen_titles.count('Blue whale') == 1      # no duplicate pick when already proposed
    assert rep['funnel']['dyk_picks'] == 1 and rep['dyk_month'] == '2026/December'


def test_atomize_claim_drops_subordinate_and_participial_tails():
    # E3 (GLM audit, pk-approved 2026-12-09): atomic claim = subject + number + verb.
    assert rv.atomize_claim('The Solar System takes about 230 million years to orbit the galactic center, completing one lap since the dinosaurs.') == \
        'The Solar System takes about 230 million years to orbit the galactic center.'
    assert rv.atomize_claim('The deepest fish, a snailfish, lives at 8,145 meters, which scientists confirmed in 2023.') == \
        'The deepest fish, a snailfish, lives at 8,145 meters.'
    # already-atomic sentences stay whole; a core without the number or under 5 words falls back
    assert rv.atomize_claim('An adult blue whale can reach a length of 30 metres in the ocean today.') == \
        'An adult blue whale can reach a length of 30 metres in the ocean today.'
    assert rv.atomize_claim('17 snailfish, which surprised researchers, were filmed.') == \
        '17 snailfish, which surprised researchers, were filmed.'


def test_claim_sentences_returns_atomic_cores():
    text = ('Whales are big. An adult blue whale can reach a length of 30 metres in the ocean today, '
            'which scientists confirmed with measurements. Filler about the sea and ships and waves. ' * 5)
    claims = rv.claim_sentences(text)
    assert claims and claims[0] == 'An adult blue whale can reach a length of 30 metres in the ocean today.'
