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
    rep = rl.run(tmp_path / 'out', twin_search=lambda q: [], twin_fetch=lambda u: '', llm=None, mined=mined, staged_path=sp,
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
    rep = rl.run(tmp_path / 'out', twin_search=lambda q: [], twin_fetch=lambda u: '', llm=None, mined={'Snailfish': {'lane': 'animal', 'found': []}},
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
    rep = rl.run(tmp_path / 'out', twin_search=lambda q: [], twin_fetch=lambda u: '', llm=None, mined=None, scored=[], staged_path=sp,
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


# ---------- pending single-source facts (pk 2026-12-09 "Fix yourself. You know the aim") ----------

def _run_once(tmp_path, scored_cards, today, pending_rows=None, reserve=None, live_check=LIVE_OK):
    tmp_path.mkdir(parents=True, exist_ok=True)
    rp, pp, hp = _paths(tmp_path, reserve or [])
    sp = tmp_path / 'staged.json'; sp.write_text('[]')
    pd = tmp_path / 'pending.json'
    if pending_rows is not None:
        pd.write_text(json.dumps({'pending': pending_rows}))
    rep = rl.run(tmp_path / 'out', twin_search=lambda q: [], twin_fetch=lambda u: '', llm=None, mined=None, scored=scored_cards, staged_path=sp,
                 pick_titles=lambda n, known_topics: [], fetch=lambda u: '', extlinks=lambda t: [],
                 write_check=lambda c: [], live_check=live_check, today=today,
                 reserve_path=rp, pack_path=pp, hist_path=hp, pending_path=pd, pause=0)
    return rep, rp, pd


def test_pending_stores_unpaired_card(tmp_path):
    one = card('Snailfish', '17 pink snailfish were filmed 7,700 m down.', 'abdn.ac.uk', 'https://b')
    rep, rp, pd = _run_once(tmp_path, [one], datetime.date(2026, 12, 9))
    assert rep['banked'] == [] and rep['funnel']['pending_added'] == 1
    rows = json.loads(pd.read_text())['pending']
    assert len(rows) == 1 and rows[0]['first_seen'] == '2026-12-09' and rows[0]['hits'] == 1


def test_pending_never_stores_numberless_claims(tmp_path):
    one = card('Snailfish', 'A very pink snailfish was filmed extremely deep.', 'abdn.ac.uk', 'https://b')
    rep, rp, pd = _run_once(tmp_path, [one], datetime.date(2026, 12, 9))
    assert rep['funnel']['pending_added'] == 0
    assert json.loads(pd.read_text())['pending'] == []


def test_pending_promotes_and_banks_when_second_source_lands(tmp_path):
    first = card('Snailfish', '17 pink snailfish were filmed 7,700 m down.', 'abdn.ac.uk', 'https://b', wow=9, lane='animal')
    rep1, rp1, pd1 = _run_once(tmp_path / 'd1', [first], datetime.date(2026, 12, 9))
    pending = json.loads(pd1.read_text())['pending']
    assert len(pending) == 1
    partner = card('Snailfish', '17 snailfish at 7,700 m were filmed.', 'nature.com', 'https://c', lane='animal')
    partner['quote'] = 'Researchers said 17 pink snailfish were filmed 7,700 m down in the trench.'
    rep2, rp2, pd2 = _run_once(tmp_path / 'd2', [partner], datetime.date(2026, 12, 11), pending_rows=pending)
    assert rep2['funnel']['pending_promoted'] == 1 and len(rep2['banked']) == 1
    saved = json.loads(rp2.read_text())['facts'][0]
    assert {s['org'] for s in saved['sources']} == {'abdn.ac.uk', 'nature.com'}
    assert json.loads(pd2.read_text())['pending'] == []      # promoted card leaves the wait list


def test_pending_not_promoted_by_same_org_or_missing_number(tmp_path):
    first = card('Snailfish', '17 pink snailfish were filmed 7,700 m down.', 'abdn.ac.uk', 'https://b', lane='animal')
    _, _, pd1 = _run_once(tmp_path / 'd1', [first], datetime.date(2026, 12, 9))
    pending = json.loads(pd1.read_text())['pending']
    same_org = card('Snailfish', '17 snailfish at 7,700 m, says the same university.', 'abdn.ac.uk', 'https://b2', lane='animal')
    rep2, _, _ = _run_once(tmp_path / 'd2', [same_org], datetime.date(2026, 12, 10), pending_rows=pending)
    assert rep2['funnel']['pending_promoted'] == 0 and rep2['banked'] == []
    no_num = card('Snailfish', 'Pink snailfish were filmed very deep.', 'nature.com', 'https://c', lane='animal')
    rep3, _, _ = _run_once(tmp_path / 'd3', [no_num], datetime.date(2026, 12, 10), pending_rows=pending)
    assert rep3['funnel']['pending_promoted'] == 0 and rep3['banked'] == []


def test_pending_expires_after_max_days(tmp_path):
    old = card('Snailfish', '17 pink snailfish were filmed 7,700 m down.', 'abdn.ac.uk', 'https://b')
    old['first_seen'] = '2026-11-24'; old['last_seen'] = '2026-11-24'; old['hits'] = 1
    rep, rp, pd = _run_once(tmp_path, [], datetime.date(2026, 12, 9), pending_rows=[old])
    assert rep['funnel']['pending_expired'] == 1
    assert json.loads(pd.read_text())['pending'] == []


def test_pending_requeued_when_banking_rejects_the_pair(tmp_path):
    first = card('Snailfish', '17 pink snailfish were filmed 7,700 m down.', 'abdn.ac.uk', 'https://b', wow=9, lane='animal')
    _, _, pd1 = _run_once(tmp_path / 'd1', [first], datetime.date(2026, 12, 9))
    pending = json.loads(pd1.read_text())['pending']
    partner = card('Snailfish', '17 snailfish at 7,700 m were filmed.', 'nature.com', 'https://c', lane='animal')
    partner['quote'] = '17 pink snailfish were filmed 7,700 m down, the journal wrote.'
    fail_live = lambda c: {'ok': False, 'reasons': [{'reason': 'quote not found live'}]}
    rep, rp, pd2 = _run_once(tmp_path / 'd2', [partner], datetime.date(2026, 12, 10),
                             pending_rows=pending, live_check=fail_live)
    assert rep['funnel']['pending_promoted'] == 1 and rep['banked'] == []
    rows = json.loads(pd2.read_text())['pending']
    assert rep['funnel']['pending_requeued'] == 1 and len(rows) == 1   # waits for a different partner


# ---------- B items (GLM audit 2026-12-09, pk 'follow everything glm last reply') ----------

def test_norm_nums_word_digit_equivalence():
    assert rl._norm_nums('One hundred seventy-six snailfish') == ['176']
    assert rl._norm_nums('17 pink snailfish were filmed 7,700 m down.') == ['17', '7700']
    assert rl._norm_nums('seventeen fish') == ['17']
    assert rl._norm_nums('no numbers here') == []


def test_pair_matches_digit_claim_against_word_number_quote():
    a = card('Snailfish', '17 pink snailfish were filmed 7,700 m down.', 'abdn.ac.uk', 'https://b')
    wordy = card('Snailfish', 'Seventeen pink snailfish were filmed seven thousand seven hundred metres down.', 'bbc.co.uk', 'https://c')
    wordy['quote'] = 'Seventeen pink snailfish were filmed 7,700 m down.'   # numbers as words+digits mix
    wordy['quote'] = 'Seventeen pink snailfish were filmed seven thousand seven hundred metres down.'
    pairs = rl.pair_cards([a, wordy])
    assert len(pairs) == 1     # word/digit equivalence: 17==seventeen, 7700==seven thousand seven hundred


def test_twin_hunt_finds_anchored_sentence_with_numbers():
    p = {'topic': 'Snailfish', 'claim': '17 pink snailfish were filmed 7,700 m down.', 'lane': 'animal',
         'source_org': 'abdn.ac.uk'}
    wiki_text = ('The snailfish family lives in the sea. ' * 10 +
                 'In 2023, snailfish researchers recorded 17 individuals at 7,700 m depth off Japan. ' +
                 'More padding about trenches and pressure. ' * 5)
    hunt = rl.twin_hunt(p, search=lambda q: ['Snailfish'], fetch=lambda u: wiki_text, pause=0)
    assert hunt is not None and '7,700' not in hunt['quote'] or hunt is not None
    assert hunt is not None and '17' in rl._norm_nums(hunt['quote'])


def test_twin_hunt_returns_none_without_number_match():
    p = {'topic': 'Snailfish', 'claim': '17 pink snailfish were filmed 7,700 m down.', 'lane': 'animal'}
    assert rl.twin_hunt(p, search=lambda q: ['Snailfish'], fetch=lambda u: 'No numbers here at all.', pause=0) is None
    assert rl.twin_hunt(p, search=lambda q: (_ for _ in ()).throw(OSError('api down')), pause=0) is None


def test_run_twin_hunts_waiting_pending_card(tmp_path):
    first = card('Snailfish', '17 pink snailfish were filmed 7,700 m down.', 'abdn.ac.uk', 'https://b', wow=9, lane='animal')
    _, _, pd1 = _run_once(tmp_path / 'd1', [first], datetime.date(2026, 12, 9))
    pending = json.loads(pd1.read_text())['pending']
    wiki_text = ('Snailfish are deep sea fish. ' * 8 +
                 'The survey reported 17 pink snailfish were filmed 7,700 m down in the trench. ' +
                 'Padding text about the deep ocean floor and water. ' * 6)
    rep2, rp2, pd2 = _run_once(tmp_path / 'd2', [], datetime.date(2026, 12, 10), pending_rows=pending)
    assert rep2['banked'] == []      # no twin without the hunt
    rep3, rp3, pd3 = _run_once_twin(tmp_path / 'd3', pending, wiki_text)
    assert rep3['funnel']['pending_promoted'] == 1 and len(rep3['banked']) == 1
    assert json.loads(pd3.read_text())['pending'] == []


def _run_once_twin(tmp_path, pending, wiki_text):
    tmp_path.mkdir(parents=True, exist_ok=True)
    rp, pp, hp = _paths(tmp_path, [])
    sp = tmp_path / 'staged.json'; sp.write_text('[]')
    pd = tmp_path / 'pending.json'; pd.write_text(json.dumps({'pending': pending}))
    rep = rl.run(tmp_path / 'out', llm=None, mined=None, scored=[], staged_path=sp,
                 pick_titles=lambda n, known_topics: [], fetch=lambda u: '', extlinks=lambda t: [],
                 write_check=lambda c: [], live_check=LIVE_OK, today=datetime.date(2026, 12, 10),
                 reserve_path=rp, pack_path=pp, hist_path=hp, pending_path=pd, pause=0,
                 twin_search=lambda q: ['Snailfish'], twin_fetch=lambda u: wiki_text)
    return rep, rp, pd


def test_mine_topic_takes_one_sentence_per_source_page(monkeypatch):
    # Two runs in a row banked nothing because every sentence for a topic came from one page, so
    # pair_cards had no second source to pair with. The budget is spread across pages instead.
    import research_live as rl
    monkeypatch.setattr(rl.rv, 'sentences', lambda txt: [txt] * 6)   # a prose page, not a stub
    monkeypatch.setattr(rl.rv, 'anchored', lambda title, s: True)
    monkeypatch.setattr(rl.rc, 'true_weird_ok', lambda s, q, u, sw: (True, ''))
    monkeypatch.setattr(rl.rc, 'source_tier', lambda u: 'major')
    links = ['https://a.example/1', 'https://b.example/2', 'https://c.example/3',
             'https://d.example/4', 'https://e.example/5', 'https://f.example/6']
    out = rl.mine_topic('Some topic', 'money', fetch=lambda u: 'page ' + u + ' says 42 things',
                        extlinks=lambda t: links, pause=0, per_topic=4)
    assert len(out['found']) == 4
    assert len({g['u'] for g in out['found']}) == 4, 'four slots must come from four different pages'

def test_mine_topic_skips_database_stub_pages(monkeypatch):
    # Most reference links for these topics are one-line abstracts; they can never carry an
    # anchored sentence, so the per-topic budget goes to prose pages instead.
    import research_live as rl
    pages = {'https://a.example/stub': ['one short abstract line'],
             'https://b.example/prose': ['sentence %d about 42 things' % i for i in range(8)]}
    monkeypatch.setattr(rl.rv, 'sentences', lambda txt: pages[txt])
    monkeypatch.setattr(rl.rv, 'anchored', lambda title, s: True)
    monkeypatch.setattr(rl.rc, 'true_weird_ok', lambda s, q, u, sw: (True, ''))
    monkeypatch.setattr(rl.rc, 'source_tier', lambda u: 'major')
    links = list(pages)
    out = rl.mine_topic('Some topic', 'money', fetch=lambda u: u, extlinks=lambda t: links, pause=0, per_topic=4)
    assert out['found'], 'prose page must yield a sentence'
    assert all(g['u'] == 'https://b.example/prose' for g in out['found'])
