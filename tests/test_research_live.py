"""Offline tests for the live auto-researcher (scripts/research_live.py). No network, no model:
every fetcher, scorer and gate input is injected. The banking path is the refill's own logic."""
import json, sys, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))

import research_live as rl

LIVE_OK = lambda c: {'ok': True, 'reasons': []}


def card(topic, claim, org, url, wow=8, lane='space'):
    return {'id': 'w-x', 'tier': 'true_weird', 'lang': 'ne', 'lane': lane, 'topic': topic,
            'text': claim, 'claim': claim, 'source_url': url, 'source_org': org,
            'quote': claim, 'verified_on_page': True, 'wow': wow}


def entry(eid, topic='Solar System', claim='The Solar System takes about 230 million years to orbit the galactic center.'):
    srcs = [{'org': 'nasa.gov', 'url': 'https://solarsystem.nasa.gov/', 'quotes': [claim]},
            {'org': 'chandra.harvard.edu', 'url': 'https://chandra.harvard.edu/x', 'quotes': [claim]}]
    return {'id': eid, 'topic': topic, 'claim': claim, 'category': 'space', 'wiki_title': topic,
            'sources': srcs, 'claims': [{'id': 'c1', 'text': claim, 'sources': srcs}],
            'do_not_state': [], 'tier': 'A', 'discovered': True, 'origin': 'researcher-youtube'}


def test_pair_requires_distinct_orgs_and_number_agreement():
    a = card('Solar System', 'The orbit takes about 230 million years.', 'nasa.gov', 'https://a')
    same_org = card('Solar System', 'The orbit takes about 230 million years, NASA notes.', 'nasa.gov', 'https://b')
    no_num = card('Solar System', 'The galaxy is really big.', 'bbc.co.uk', 'https://c')
    match = card('Solar System', 'It completes one orbit in about 230 million years.', 'chandra.harvard.edu', 'https://d')
    assert rl.pair_cards([a, same_org]) == []                      # same org: no pair
    assert rl.pair_cards([a, no_num]) == []                        # number missing: no pair
    pairs = rl.pair_cards([a, match])
    assert len(pairs) == 1 and pairs[0][1]['source_org'] == 'chandra.harvard.edu'


def test_pair_picks_highest_wow_as_primary():
    low = card('Snailfish', '17 snailfish were filmed at 7,700 m down.', 'bbc.co.uk', 'https://a', wow=7)
    high = card('Snailfish', '17 pink snailfish were filmed 7,700 m down in the Mariana Trench.', 'abdn.ac.uk', 'https://b', wow=9)
    back = card('Snailfish', 'A shoal of 17 snailfish at 7,700 m was recorded.', 'nature.com', 'https://c', wow=7)
    pairs = rl.pair_cards([low, high, back])
    assert pairs[0][0]['source_org'] == 'abdn.ac.uk'


def test_assemble_entry_shape():
    p = card('Snailfish', '17 pink snailfish were filmed 7,700 m down.', 'abdn.ac.uk', 'https://b')
    s = card('Snailfish', 'A shoal of 17 snailfish at 7,700 m was recorded.', 'bbc.co.uk', 'https://c')
    e = rl.assemble_entry(p, s)
    assert e['tier'] == 'A' and len(e['sources']) == 2 and e['claims'][0]['sources'] == e['sources']
    assert e['origin'] == 'researcher-youtube' and e['id'] and ' ' not in e['id']


def _paths(tmp_path, reserve):
    rp = tmp_path / 'reserve.json'; rp.write_text(json.dumps({'facts': reserve}))
    pp = tmp_path / 'pack.json'; pp.write_text(json.dumps({'facts': []}))
    hp = tmp_path / 'hist.json'; hp.write_text(json.dumps({}))
    return rp, pp, hp


def test_bank_only_gate_passers_and_stamps_expiry(tmp_path):
    rp, pp, hp = _paths(tmp_path, [])
    ok = entry('fact-ok')
    bad = entry('fact-bad', topic='Snailfish', claim='17 pink snailfish were filmed 7,700 m down in the Mariana Trench.')
    wc = lambda c: [] if c['id'] == 'fact-ok' else ['write stage: would fail']
    banked, rows = rl.bank(tmp_path, [ok, bad], write_check=wc, live_check=LIVE_OK,
                           today=datetime.date(2026, 12, 8), reserve_path=rp, pack_path=pp, hist_path=hp)
    assert banked == ['fact-ok']
    saved = json.loads(rp.read_text())['facts']
    assert len(saved) == 1 and saved[0]['reserve_since'] == '2026-12-08' and saved[0]['expires'] == '2027-03-08'
    assert rows[1]['rejected'].startswith('write stage:')


def test_bank_empty_writes_nothing(tmp_path):
    rp, pp, hp = _paths(tmp_path, [entry('old-fact')])
    before = rp.read_text()
    banked, _ = rl.bank(tmp_path, [], write_check=lambda c: [], live_check=LIVE_OK, reserve_path=rp, pack_path=pp, hist_path=hp)
    assert banked == [] and rp.read_text() == before


def test_bank_dedupes_against_existing_reserve(tmp_path):
    rp, pp, hp = _paths(tmp_path, [entry('fact-ok')])
    dupe = entry('fact-new', topic='Solar System', claim='The Solar System takes about 230 million years to orbit the galactic center.')
    banked, rows = rl.bank(tmp_path, [dupe], write_check=lambda c: [], live_check=LIVE_OK, reserve_path=rp, pack_path=pp, hist_path=hp)
    assert banked == [] and 'rejected' in rows[0]


def test_run_banks_staged_without_scorer_and_never_banks_unscored(tmp_path):
    rp, pp, hp = _paths(tmp_path, [])
    sp = tmp_path / 'staged.json'; sp.write_text(json.dumps([entry('staged-1')]))
    mined = {'Snailfish': {'lane': 'animal', 'found': [{'s': '17 snailfish were filmed at 7,700 m down.', 'u': 'https://a'}]}}
    rep = rl.run(tmp_path / 'out', llm=None, mined=mined, staged_path=sp,
                 pick_titles=lambda n, known_topics: [], write_check=lambda c: [], live_check=LIVE_OK,
                 today=datetime.date(2026, 12, 8), reserve_path=rp, pack_path=pp, hist_path=hp)
    assert rep['banked'] == ['staged-1']                       # pk-approved fact banks with no scorer
    assert 'no scorer' in rep.get('scoring', '')               # and mining banks nothing unscored
    assert len(json.loads(rp.read_text())['facts']) == 1


def test_run_assembles_and_banks_two_source_facts(tmp_path):
    rp, pp, hp = _paths(tmp_path, [])
    sp = tmp_path / 'staged.json'; sp.write_text('[]')
    scored = [card('Snailfish', '17 pink snailfish were filmed 7,700 m down.', 'abdn.ac.uk', 'https://b', wow=9, lane='animal'),
              card('Snailfish', 'Researchers said 17 pink snailfish were filmed 7,700 m down in the trench.', 'bbc.co.uk', 'https://c', wow=7, lane='animal')]
    rep = rl.run(tmp_path / 'out', llm=None, mined={'Snailfish': {'lane': 'animal', 'found': []}},
                 scored=scored, staged_path=sp, pick_titles=lambda n, known_topics: [],
                 write_check=lambda c: [], live_check=LIVE_OK, today=datetime.date(2026, 12, 8),
                 reserve_path=rp, pack_path=pp, hist_path=hp)
    assert len(rep['banked']) == 1
    saved = json.loads(rp.read_text())['facts'][0]
    assert len(saved['sources']) == 2 and saved['tier'] == 'A'


def test_run_uses_fallback_titles_without_pool(tmp_path):
    rp, pp, hp = _paths(tmp_path, [])
    sp = tmp_path / 'staged.json'; sp.write_text('[]')
    seen = {}
    def pick(n, known_topics):
        seen['n'] = n
        return [{'title': 'Axolotl', 'lane': 'animal', 'views': 0}]
    rep = rl.run(tmp_path / 'out', llm=None, mined=None, scored=[], staged_path=sp,
                 pick_titles=pick, fetch=lambda u: '', extlinks=lambda t: [],
                 write_check=lambda c: [], live_check=LIVE_OK, reserve_path=rp, pack_path=pp, hist_path=hp, pause=0)
    assert rep['topic_source'] == 'wikipedia-lanes-fallback' and seen['n'] > 0
    assert rep['funnel']['topics'] == 1


def test_bank_rejects_on_live_evidence_failure(tmp_path):
    rp, pp, hp = _paths(tmp_path, [])
    live = lambda c: {'ok': False, 'reasons': [{'claim_id': 'c1', 'reason': "sources share an owner group: ['NASA', 'NASA']"}]}
    banked, rows = rl.bank(tmp_path, [entry('fact-live')], write_check=lambda c: [], live_check=live,
                           reserve_path=rp, pack_path=pp, hist_path=hp)
    assert banked == [] and rows[0]['rejected'].startswith('live evidence: sources share an owner group')
    assert json.loads(rp.read_text())['facts'] == []


def test_bank_stops_on_source_limit(tmp_path):
    rp, pp, hp = _paths(tmp_path, [])
    import topic_gate
    def live(c):
        raise topic_gate.TopicLimitStop('Source HTTP limit/service error 429 at https://x')
    banked, rows = rl.bank(tmp_path, [entry('fact-a'), entry('fact-b', topic='Axolotl', claim='An axolotl can regrow a leg 5 times.')],
                           write_check=lambda c: [], live_check=live, reserve_path=rp, pack_path=pp, hist_path=hp)
    assert banked == [] and 'source limit' in rows[0]['rejected'] and len(rows) == 1   # stops, no retry loop


def test_bank_rejects_fragment_quotes_not_stating_full_claim(tmp_path):
    # pk 2026-12-08: complementary-fragment quotes (the snailfish run-48026646586 M02 pattern)
    # must be rejected at admission; nothing is loosened, the check is the write stage's own rule.
    rp, pp, hp = _paths(tmp_path, [])
    claim = 'A snailfish was filmed 8145 metres down in the Mariana Trench.'
    frag = entry('fact-frag', topic='Snailfish', claim=claim)
    frag['claims'][0]['text'] = claim
    frag['claims'][0]['sources'] = [
        {'org': 'nasa.gov', 'url': 'https://solarsystem.nasa.gov/', 'quotes': ['a type of snailfish at depths of 8145 metres deep']},
        {'org': 'chandra.harvard.edu', 'url': 'https://chandra.harvard.edu/x', 'quotes': ['The deepest we found it was at 8145m']}]
    frag['sources'] = frag['claims'][0]['sources']
    banked, rows = rl.bank(tmp_path, [frag], write_check=lambda c: [], live_check=LIVE_OK,
                           reserve_path=rp, pack_path=pp, hist_path=hp)
    assert banked == [] and rows[0]['rejected'].startswith('reel-proof:')


def test_bank_rejects_quote_number_set_mismatch(tmp_path):
    rp, pp, hp = _paths(tmp_path, [])
    claim = '17 snailfish were filmed at 7,700 m down.'
    mismatch = entry('fact-mismatch', topic='Snailfish', claim=claim)
    mismatch['claims'][0]['text'] = claim
    mismatch['claims'][0]['sources'] = [
        {'org': 'nasa.gov', 'url': 'https://solarsystem.nasa.gov/', 'quotes': [claim]},
        {'org': 'chandra.harvard.edu', 'url': 'https://chandra.harvard.edu/x', 'quotes': [claim + ' A second dive reached 8,100 m.']}]
    mismatch['sources'] = mismatch['claims'][0]['sources']
    banked, rows = rl.bank(tmp_path, [mismatch], write_check=lambda c: [], live_check=LIVE_OK,
                           reserve_path=rp, pack_path=pp, hist_path=hp)
    assert banked == [] and rows[0]['rejected'].startswith('reel-proof:')


def test_bank_accepts_ordered_paraphrase_quote_pair(tmp_path):
    # same fact, each source in its own words, claim tokens in order in both: banks.
    rp, pp, hp = _paths(tmp_path, [])
    claim = 'A snailfish at 8,145 meters is the deepest fish ever filmed.'
    ok = entry('fact-reelproof', topic='Snailfish', claim=claim)
    ok['claims'][0]['text'] = claim
    ok['claims'][0]['sources'] = [
        {'org': 'nasa.gov', 'url': 'https://solarsystem.nasa.gov/',
         'quotes': ['This snailfish at 8,145 meters is a record for the deepest fish ever filmed.']},
        {'org': 'chandra.harvard.edu', 'url': 'https://chandra.harvard.edu/x',
         'quotes': ['A snailfish living at 8,145 meters down is the deepest fish ever filmed, researchers said.']}]
    ok['sources'] = ok['claims'][0]['sources']
    banked, rows = rl.bank(tmp_path, [ok], write_check=lambda c: [], live_check=LIVE_OK,
                           reserve_path=rp, pack_path=pp, hist_path=hp)
    assert banked == ['fact-reelproof'] and rows[0].get('banked') is True
