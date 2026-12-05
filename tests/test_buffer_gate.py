import sys, pathlib, datetime
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
import buffer_gate as g

V = {'width': 1080, 'height': 1920, 'pix_fmt': 'yuv420p', 'duration': 29.5, 'bytes': 8_000_000}
CFG = {'enabled': True, 'max_posts_per_day': 3, 'caption': 'cap', 'ai_label': 'off', 'channels': ['tiktok'],
       'post_slots': ['07:30', '16:00', '20:00']}
NOW = datetime.datetime(2026, 11, 30, 10, 0, tzinfo=datetime.timezone.utc)
VOICE_PRIMARY = {'used': 'km', 'primary': 'km', 'fell_back': False}
OK = dict(mode='auto', cfg=CFG, ledger={'posts': []}, now=NOW, source_run='123', source_conclusion='success',
          caption='cap', ai_label='off', channels='tiktok', video=V, have_key=True, voice=VOICE_PRIMARY, voice_ok=False)


def run(**kw):
    a = dict(OK); a.update(kw)
    return g.decide(**a)


def test_all_conditions_allow():
    assert run() == (True, [])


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
    for kw in [dict(caption='x'), dict(ai_label='on'), dict(channels='tiktok,youtube'), dict(video=None),
               dict(have_key=False), dict(source_run='abc'), dict(video=dict(V, width=720)), dict(video=dict(V, duration=1))]:
        assert not run(**kw)[0], kw


def test_per_story_caption_with_disclosure_and_hashtags_allows():
    cap = 'About 71 percent. How about that?\ncap\n#khabarminute #facts #earth'
    assert run(caption=cap)[0]


def test_caption_without_disclosure_or_too_long_blocks():
    assert not run(caption='About 71 percent\n#khabarminute')[0]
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
