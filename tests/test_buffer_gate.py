import sys, pathlib, datetime
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
import buffer_gate as g

V = {'width': 1080, 'height': 1920, 'pix_fmt': 'yuv420p', 'duration': 29.5, 'bytes': 8_000_000}
CFG = {'enabled': True, 'max_posts_per_day': 3, 'ai_label': 'on', 'channels': ['tiktok'],
       'post_slots': ['07:30', '16:00', '20:00']}
NOW = datetime.datetime(2026, 11, 30, 10, 0, tzinfo=datetime.timezone.utc)
VOICE_PRIMARY = {'used': 'km', 'primary': 'km', 'fell_back': False}
OK = dict(mode='auto', cfg=CFG, ledger={'posts': []}, now=NOW, source_run='123', source_conclusion='success',
          caption='cap', ai_label='on', channels='tiktok', video=V, have_key=True, voice=VOICE_PRIMARY, voice_ok=False)


def run(**kw):
    a = dict(OK); a.update(kw)
    return g.decide(**a)


def test_all_conditions_allow():
    assert run() == (True, [])


def test_language_guard_only_posts_the_configured_language():
    # pk 2026-12-10 via main ("Let's post nepali"): auto stays on, content must be Nepali. A reel that
    # records another language, or records none at all, leaves the slot empty.
    ne = dict(CFG, language='ne')
    # 2026-12-12 (audit): a Nepali reel now needs a Nepali caption too, so the allowed case carries one.
    ne_cap = 'गत्लाङका घरमा जस्तापाता छाना #khabarminute'
    assert run(cfg=ne, reel_lang='ne', caption=ne_cap)[0]
    assert not run(cfg=ne, reel_lang='en', caption=ne_cap)[0]
    assert not run(cfg=ne, reel_lang=None, caption=ne_cap)[0]
    assert not run(cfg=ne, reel_lang='', caption=ne_cap)[0]
    # an English caption on a Nepali reel is refused, whatever the reel records
    assert not run(cfg=ne, reel_lang='ne', caption='cap')[0]
    # a config without the key keeps the old behaviour: no language requirement
    assert run()[0]


def test_missing_or_invalid_slots_block():
    assert not run(cfg=dict(CFG, post_slots=[]))[0]
    assert not run(cfg=dict(CFG, post_slots=['junk']))[0]
    assert not run(cfg={k: v for k, v in CFG.items() if k != 'post_slots'})[0]


def test_preview_and_switch_off_block():
    assert not run(mode='preview')[0]
    assert not run(cfg=dict(CFG, enabled=False))[0]


def test_failed_or_unfinished_join_never_uploads():
    for c in ['failure', 'cancelled', '', 'in_progress']:
        assert not run(source_conclusion=c)[0], c


def test_content_rules_block():
    for kw in [dict(caption=''), dict(ai_label='off'), dict(channels='tiktok,youtube'), dict(video=None),
               dict(have_key=False), dict(source_run='abc'), dict(video=dict(V, width=720)), dict(video=dict(V, duration=1))]:
        assert not run(**kw)[0], kw


def test_per_story_caption_with_source_line_and_hashtags_allows():
    cap = 'About 71 percent. How about that?\nSource: nasa.gov\n#khabarminute #facts #earth'
    assert run(caption=cap)[0]


def test_caption_without_disclosure_now_allows_but_too_long_blocks():
    # pk 2026-12-09 ('remove'): no AI disclosure line is required any more; the other caption
    # rules (present, length, hashtag count) still hold.
    assert run(caption='About 71 percent\n#khabarminute')[0]
    assert not run(caption='')[0]
    assert not run(caption='cap ' + 'x' * 2000)[0]
    assert not run(caption='cap ' + ' '.join('#t%d' % i for i in range(31)))[0]


def test_daily_cap_counts_nepal_day_and_blocks_duplicates():
    same = [{'at': '2026-11-30T05:00:00+05:45', 'source_run': str(i)} for i in range(3)]
    assert not run(ledger={'posts': same})[0]
    other_day = [{'at': '2026-11-29T05:00:00+05:45', 'source_run': str(i)} for i in range(3)]
    assert run(ledger={'posts': other_day})[0]
    assert not run(ledger={'posts': [{'at': '2026-11-29T05:00:00+05:45', 'source_run': '123'}]})[0]


def test_voice_from_approved_primary_route_allows():
    assert run()[0]


def test_missing_voice_record_blocks():
    ok, why = run(voice=None)
    assert not ok
    assert any('voice' in w for w in why)


def test_fallback_voice_never_auto_posts():
    fb = {'used': 'interactions', 'primary': 'km', 'fell_back': True}
    ok, why = run(voice=fb)
    assert not ok
    assert any('fell back' in w for w in why)
    # same block when fell_back flag is absent but the routes differ
    assert not run(voice={'used': 'interactions', 'primary': 'km'})[0]


def test_pk_voice_approval_is_one_off_for_that_reel():
    fb = {'used': 'interactions', 'primary': 'km', 'fell_back': True}
    assert run(voice=fb, voice_ok=True)[0]
    # the next reel from the same fallback route is blocked again
    assert not run(voice=fb, voice_ok=False, source_run='124')[0]


def test_repo_state_voice_approval_allows_that_reel_only():
    fb = {'used': 'interactions', 'primary': 'km', 'fell_back': True}
    assert not run(voice=fb, voice_approved=False)[0]
    assert run(voice=fb, voice_approved=True)[0]
    # approval never rescues other unmet conditions
    assert not run(voice=fb, voice_approved=True, video=None)[0]


def test_same_reel_booked_from_another_join_run_blocks():
    # 2026-12-08: two join runs of one top run each passed the source_run guard and booked the same reel twice.
    led = {'posts': [{'source_run': '999', 'origin': '555', 'status': 'scheduled'}]}
    allowed, why = run(source_run='1000', origin='555', ledger=led)
    assert not allowed
    assert any('already booked' in w for w in why)


def test_origin_blocks_while_attempting_or_posted_too():
    for st in ('attempting', 'posted'):
        led = {'posts': [{'source_run': '999', 'origin': '555', 'status': st}]}
        allowed, why = run(source_run='1000', origin='555', ledger=led)
        assert not allowed, st
        assert any('already booked' in w for w in why)


def test_refused_origin_entry_does_not_block():
    # a refused entry never booked a slot, so the reel may still be booked from a later join
    led = {'posts': [{'source_run': '999', 'origin': '555', 'status': 'refused'}]}
    allowed, why = run(source_run='1000', origin='555', ledger=led)
    assert allowed, why


def test_missing_origin_in_artifact_skips_the_origin_check():
    # old join artifacts have no join-meta.json: the source_run guard still applies, nothing else changes
    led = {'posts': [{'source_run': '999', 'origin': '555', 'status': 'scheduled'}]}
    allowed, why = run(source_run='1000', ledger=led)
    assert allowed, why


def test_ledger_entries_without_origin_field_do_not_crash():
    led = {'posts': [{'source_run': '999', 'status': 'posted'}]}
    allowed, why = run(source_run='1000', origin='555', ledger=led)
    assert allowed, why
