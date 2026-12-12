"""The second 2026-12-12 audit round: the interactions between the first round's fixes.

Each test here failed before its fix. Two of them are static checks of workflow files, because the bug was a line of
shell/python inside a workflow that no unit test can reach any other way.
"""
import datetime
import json
import os
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import bounded_repair as br        # noqa: E402
import buffer_gate as g            # noqa: E402
import buffer_post as bp           # noqa: E402
import post_reconcile as pr        # noqa: E402
import prevoice_repair as pvr      # noqa: E402

NOW = datetime.datetime(2026, 12, 12, 14, 0, tzinfo=datetime.timezone.utc)
VIDEO = {'width': 1080, 'height': 1920, 'pix_fmt': 'yuv420p', 'duration': 29.5, 'bytes': 8_000_000}
VOICE = {'used': 'km', 'primary': 'km', 'fell_back': False}
NE_CAP = 'गत्लाङका घरमा जस्तापाता छाना #khabarminute'


def cfg(**kw):
    c = {'enabled': True, 'max_posts_per_day': 4, 'ai_label': 'on', 'post_mode': 'immediate',
         'language': 'ne', 'channels': ['tiktok', 'youtube', 'facebook'], 'caption': NE_CAP}
    c.update(kw)
    return c


# ------------------------------------------------------------------ 1. an unknown outcome is not a refusal

def _poster(tmp_path, channels, fail_services=(), transport=True, ledger_posts=None):
    (tmp_path / 'assets').mkdir(exist_ok=True)
    (tmp_path / 'assets/auto_post.json').write_text(json.dumps(cfg()))
    (tmp_path / 'assets/posted_ledger.json').write_text(json.dumps({'posts': ledger_posts or []}))
    (tmp_path / 'cap.txt').write_text(NE_CAP)

    def fake_gql(key, query, variables=None):
        if 'organizations' in query:
            return {'data': {'account': {'organizations': [{'id': 'o1'}]}}}
        if 'channels' in query:
            return {'data': {'channels': channels}}
        svc = {'t1': 'tiktok', 'y1': 'youtube', 'f1': 'facebook'}[variables['input']['channelId']]
        if svc in fail_services:
            if transport:
                raise TimeoutError('connection reset after the request was sent')
            return {'data': {'createPost': {}}, 'errors': [{'message': 'channel is locked'}]}
        return {'data': {'createPost': {'post': {'id': 'post-' + svc}}}}

    env = {'BUFFER_API_KEY': 'k', 'VIDEO': 'v.mp4', 'VIDEO_URL': 'https://x/y.mp4', 'SOURCE_RUN': '555',
           'CAPTION_FILE': 'cap.txt'}
    cwd = os.getcwd()
    os.chdir(tmp_path)
    try:
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch.object(bp, 'check_url', lambda u, v: ''), \
             mock.patch.object(bp, 'gql', fake_gql), \
             mock.patch.object(bp, 'commit_ledger', lambda m: True):
            code = bp.main()
    finally:
        os.chdir(cwd)
    return code, json.loads((tmp_path / 'assets/posted_ledger.json').read_text())['posts']


def test_a_transport_error_is_unknown_not_refused(tmp_path):
    code, posts = _poster(tmp_path, [{'id': 't1', 'service': 'tiktok'}], fail_services=('tiktok',))
    assert code == 1
    assert posts[-1]['status'] == 'unknown'
    # it holds its cap slot: 'unknown' is not a dead status. buffer_post stamps the row with the real clock, so the
    # counter is read with the real clock too; NOW is a fixed instant and the Nepal day rolls over at 18:15Z.
    assert len(g.posts_today({'posts': posts}, datetime.datetime.now(datetime.timezone.utc))) == 1
    # and the gate will not re-post it on a guess
    allowed, why = g.decide('auto', cfg(), {'posts': posts}, NOW, '555', 'success', NE_CAP, 'on', '', VIDEO, True,
                            voice=VOICE, reel_lang='ne')
    assert not allowed
    assert any('already posted' in w for w in why)


def test_a_definite_refusal_from_every_channel_is_still_refused(tmp_path):
    code, posts = _poster(tmp_path, [{'id': 't1', 'service': 'tiktok'}], fail_services=('tiktok',), transport=False)
    assert code == 1
    assert posts[-1]['status'] == 'refused'
    assert g.posts_today({'posts': posts}, NOW) == []


# ------------------------------------------------------------------ 2. the collector re-dispatches a refused run

def test_the_collector_redispatches_a_refused_run():
    text = (ROOT / '.github/workflows/khabar-brain-auto-collect.yml').read_text()
    line = [l for l in text.splitlines() if 'already in the ledger' in l][0]
    assert "p.get('status')!='refused'" in line


# ------------------------------------------------------------------ 3. only this run's attempting row is updated

def test_a_retry_does_not_bring_an_older_refused_row_back_to_life(tmp_path):
    old = {'source_run': '555', 'status': 'refused', 'at': '2026-12-12T09:00:00+05:45', 'caption': NE_CAP}
    code, posts = _poster(tmp_path, [{'id': 't1', 'service': 'tiktok'}], ledger_posts=[old])
    assert code == 0
    assert posts[0]['status'] == 'refused'      # the earlier refusal is history, not a live booking
    assert posts[1]['status'] == 'posted'
    assert len(g.posts_today({'posts': posts}, datetime.datetime.now(datetime.timezone.utc))) == 1


# ------------------------------------------------------------------ 4. the re-book path

def test_a_rebook_is_refused_in_immediate_mode():
    entry = {'source_run': '555', 'status': 'missed', 'gate_passed': True, 'caption': NE_CAP,
             'video_url': 'https://x/y.mp4', 'post_id': 'p1'}
    plan, why = pr.rebook_plan(entry, cfg(), {'posts': [entry]}, NOW)
    assert plan is None
    assert 'immediate mode' in why


def test_mark_rebook_survives_a_missing_slot():
    entry = {'post_id': 'p1', 'scheduled_for': '2026-12-12T10:00:00+00:00', 'status': 'missed'}
    pr.mark_rebook(entry, 'p2', None, NOW)     # must not raise on iso(None)
    assert entry['status'] == 'scheduled' and entry['post_id'] == 'p2'


# ------------------------------------------------------------------ 5. the two direct model calls are counted

def test_a_direct_model_call_is_counted_against_the_topic_budget():
    br.CALLS = 0
    br._TOPIC_START = None
    try:
        before = br.CALLS
        br.spend('emotion-key-ask')
        assert br.CALLS == before + 1
        br.begin_topic()
        for _ in range(br.TOPIC_CALL_BUDGET):
            br.spend('x')
        try:
            br.spend('one too many')
            raise AssertionError('the topic budget did not refuse the call')
        except br.StageRejected as exc:
            assert str(exc).startswith('Topic')
    finally:
        br.CALLS = 0
        br._TOPIC_START = None


def test_the_repair_and_the_emotion_ask_call_spend():
    src = (ROOT / 'scripts/brain.py').read_text()
    assert "_br_k.spend('emotion-key-ask')" in src
    assert "_br_r.spend('prevoice-repair')" in src


# ------------------------------------------------------------------ 6. the caption keeps its language

def test_a_long_hook_is_shortened_not_replaced_by_the_english_topic(tmp_path):
    import subprocess
    story = tmp_path / 'story'
    story.mkdir()
    hook = ('गत्लाङ गाउँका हरेक घरको छानो अहिले जस्तापाताले ढाकिएको छ र यो परिवर्तन गाउँलेहरूले नै मिलेर गरेका हुन् '
            'भनेर स्थानीयले बताए, अझै केही घरमा पुरानै टिनको छानो छ')
    assert len(hook) > 150
    (story / 'script.json').write_text(json.dumps({'lines': [{'n': 1, 'role': 'hook', 'text': hook}]}))
    (story / 'research.json').write_text(json.dumps({'topic': 'Gatlhung village tin roofs replaced',
                                                     'claims': [{'sources': [{'publisher': 'Onlinekhabar'}]}]}))
    r = subprocess.run([sys.executable, str(ROOT / 'scripts/make_caption.py'), str(story)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    first = (story / 'caption_post.txt').read_text().splitlines()[0]
    assert any('\u0900' <= ch <= '\u097f' for ch in first), first
    assert 'Gatlhung village' not in first
    assert len(first) <= 150


def test_the_join_artifact_carries_the_youtube_title():
    text = (ROOT / '.github/workflows/khabar-brain-join-test.yml').read_text()
    assert 'cp parts/title.txt title.txt' in text
    assert 'title.txt' in text.split('name: join-test')[1].split('retention-days')[0]


# ------------------------------------------------------------------ 7. the repair cannot invent words

LINES = [{'n': 1, 'text': 'गतलुङका ४० घरमा टिनको छानो', 'claims': ['c1'], 'emotion': 'flat', 'role': 'hook'},
         {'n': 2, 'text': 'अब सबै घर सुरक्षित छन्', 'claims': ['c2'], 'emotion': 'warm', 'role': 'key'}]


def test_a_repair_that_invents_a_phrase_is_refused():
    answer = [dict(l) for l in LINES]
    answer[0]['text'] = 'गतलुङका ४० घरमा टिनको छानो अब सुन्दर देखिन्छ'
    fixed, why = pvr.apply(LINES, answer, may_change=[1])
    assert fixed is None
    assert 'never used' in why and 'सुन्दर' in why


def test_a_repair_that_reuses_the_scripts_own_words_is_accepted():
    answer = [dict(l) for l in LINES]
    answer[0]['text'] = 'गतलुङका ४० घरमा टिनको छानो सुरक्षित छन्'
    fixed, why = pvr.apply(LINES, answer, may_change=[1])
    assert why == ''
    assert fixed[0]['claims'] == ['c1']


# ------------------------------------------------------------------ 8. the sweep sees what posted and what is stuck

def test_a_posted_row_without_a_link_gets_one_recorded():
    led = {'posts': [{'source_run': '555', 'status': 'posted', 'post_id': 'p1'}]}
    out = pr.reconcile(led, now=NOW, read=lambda key, pid: (
        {'status': 'sent', 'externalLink': 'https://www.tiktok.com/@khabarminute/video/1'}, {}, 'x'), key='k')
    assert led['posts'][0]['tiktok_url'] == 'https://www.tiktok.com/@khabarminute/video/1'
    assert led['posts'][0]['status'] == 'posted'
    assert out['linked']


def test_an_attempting_row_with_no_slot_is_classified_by_its_own_age():
    fresh = {'source_run': '1', 'status': 'attempting', 'at': (NOW - datetime.timedelta(minutes=5)).isoformat()}
    stale = {'source_run': '2', 'status': 'attempting', 'at': (NOW - datetime.timedelta(hours=3)).isoformat()}
    led = {'posts': [fresh, stale]}
    out = pr.reconcile(led, now=NOW, read=lambda key, pid: (None, {}, None), key='k')
    assert fresh['status'] == 'attempting'
    assert stale['status'] == 'unknown'
    assert out['unknown'] and 'check Buffer' in out['unknown'][0]['why']
    # an unknown row still holds its cap slot, so the sweep cannot silently free a reel it never confirmed
    # the fresh one still counts and so does the unknown one: neither is freed on a guess
    assert len(g.posts_today(led, NOW)) == 2


def test_an_unknown_row_is_never_reclassified_as_rebookable():
    """main: keep the unknown state non-retryable. A row whose call may have gone out must never become 'missed',
    because 'missed' is what makes the sweep re-book it."""
    entry = {'source_run': '9', 'status': 'unknown', 'post_id': 'p9',
             'scheduled_for': (NOW - datetime.timedelta(hours=3)).isoformat(), 'gate_passed': True,
             'caption': NE_CAP, 'video_url': 'https://x/y.mp4'}
    led = {'posts': [entry]}
    out = pr.reconcile(led, now=NOW, read=lambda key, pid: ({'status': 'queued'}, {}, 'x'), key='k')
    assert entry['status'] == 'unknown'
    assert out['missed'] == [] and out['unknown']
    # and the re-book path itself refuses anything that is not a missed booking
    plan, why = pr.rebook_plan(entry, cfg(post_mode='slots', post_slots=['07:30']), led, NOW)
    assert plan is None and 'missed' in why


# ------------------------------------------------------------------ 9 + 10. the two leftovers

def test_the_gate_does_not_default_a_missing_channel_list(tmp_path):
    """With no CHANNELS at all, the config alone decides. (A default of 'tiktok' refused every post the day tiktok
    left the config.)"""
    (tmp_path / 'assets').mkdir()
    (tmp_path / 'reel').mkdir()
    (tmp_path / 'assets/auto_post.json').write_text(json.dumps(cfg()))
    (tmp_path / 'assets/posted_ledger.json').write_text(json.dumps({'posts': []}))
    (tmp_path / 'reel/cap.txt').write_text(NE_CAP)
    (tmp_path / 'reel/draft_reel.mp4').write_bytes(b'\x00' * 64)
    (tmp_path / 'reel/tts-route.json').write_text(json.dumps(VOICE))
    (tmp_path / 'reel/join-meta.json').write_text(json.dumps({'top_run': '1', 'lang': 'ne'}))
    out = tmp_path / 'gh_output'
    out.write_text('')
    env = {'MODE': 'auto', 'SOURCE_RUN': '1', 'SOURCE_CONCLUSION': 'success', 'VIDEO': 'reel/draft_reel.mp4',
           'CAPTION_FILE': 'reel/cap.txt', 'HAVE_KEY': 'yes', 'VOICE_OK': 'no', 'GITHUB_OUTPUT': str(out)}
    cwd = os.getcwd()
    os.chdir(tmp_path)
    try:
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(g, 'probe', lambda p: VIDEO):
            g.main()
    finally:
        os.chdir(cwd)
    assert 'allowed=true' in out.read_text()


def test_no_tiktok_post_means_no_tiktok_id(tmp_path):
    code, posts = _poster(tmp_path, [{'id': 'y1', 'service': 'youtube'}])
    assert code == 0
    assert 'post_id' not in posts[-1]
    assert posts[-1]['channels'][0]['post_id'] == 'post-youtube'
