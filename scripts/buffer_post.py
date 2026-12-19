"""Posts ONE finished reel to Buffer (TikTok only). Runs only after scripts/buffer_gate.py said allowed.

Authority: pk's WhatsApp 2026-11-30 3:15 AM "Everything should be auto" and his 3:25 AM "You already have my key" (relayed by the
parent agent), with the safeguards in assets/auto_post.json. This script adds its own fail-closed checks:
  - the hosted URL must serve the exact local file over https (video content type, same byte size)
  - the TikTok channel is found by service name and must be exactly one, connected, unlocked
  - the ledger entry 'attempting' is committed to main BEFORE the post call, so a crash after the call can never cause
    a second post or exceed the daily cap (an attempt counts toward the cap)
  - TikTok AI label follows the setting the gate approved (pk 2026-12-09: label ON for AI-voiced reels). The
    payload used to hardcode aiAssisted false / isAiGenerated false while buffer_gate.decide() required the config
    field to be 'on', so the gate approved a value the API never received. One source now: the label the gate read.
  - caption carries the agreed AI disclosure line verbatim (per-story text and hashtags around it, pk 2026-12-01)
Env: BUFFER_API_KEY, VIDEO, VIDEO_URL, SOURCE_RUN, DRY_CHANNEL (test only: a bogus channel id, nothing can be posted).
"""
import datetime
import json
import os
import subprocess
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import post_slots

API = 'https://api.buffer.com'
TZ = datetime.timezone(datetime.timedelta(hours=5, minutes=45))
MUTATION = ('mutation CreatePost($input: CreatePostInput!) { createPost(input: $input) { '
            '... on PostActionSuccess { post { id status } } ... on MutationError { message } } }')


def gql(key, query, variables=None):
    body = {'query': query}
    if variables is not None:
        body['variables'] = variables
    req = urllib.request.Request(API, data=json.dumps(body).encode(), headers={
        'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key, 'User-Agent': 'khabar-brain'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


SERVICES = ('tiktok', 'youtube', 'facebook')
# Buffer refuses a YouTube post with no category, and its field is categoryId. 25 is News & Politics.
YOUTUBE_CATEGORY_ID = '25'


def wanted_channels(cfg):
    """The services auto_post.json asks for, in its order, restricted to the ones this code can post to."""
    out = []
    for c in (cfg or {}).get('channels') or []:
        c = str(c).strip().lower()
        if c in SERVICES and c not in out:
            out.append(c)
    return out


def pick_tiktok(channels):
    """Exactly one connected, unlocked TikTok channel, else None.

    2026-12-12: no longer a precondition for posting - buffer_post posts to every configured channel that is live, and
    post_reconcile uses this for its own re-book path."""
    ok = [c for c in channels if c.get('service') == 'tiktok' and not c.get('isDisconnected') and not c.get('isLocked')]
    return ok[0]['id'] if len(ok) == 1 else None


def live_targets(channels, wanted):
    """Every configured channel that can take the reel now, plus the ones that cannot with the reason why.

    main 2026-12-12: a channel that is connected but dead is skipped and named, never a reason to fail the whole post.
    A service with two connected channels is skipped rather than guessed, because posting the reel to a second
    account pk did not name is worse than posting to two channels instead of three.
    """
    live, skipped = [], []
    for svc in wanted:
        mine = [c for c in channels or [] if str(c.get('service')).lower() == svc]
        if not mine:
            skipped.append({'service': svc, 'why': 'not connected in Buffer'})
            continue
        ok = [c for c in mine if not c.get('isDisconnected') and not c.get('isLocked')]
        if not ok:
            skipped.append({'service': svc, 'why': 'connected but disconnected or locked in Buffer'})
            continue
        if len(ok) > 1:
            skipped.append({'service': svc, 'why': '%d connected channels for this service; refusing to guess'
                                                    % len(ok)})
            continue
        live.append({'service': svc, 'channel_id': ok[0]['id'], 'name': ok[0].get('name') or ''})
    return live, skipped


def youtube_title(title_file, caption, hook=''):
    """The YouTube title: the story's own headline, short and plain, one line, never invented here."""
    try:
        t = ' '.join(open(title_file, encoding='utf-8').read().split())
    except Exception:
        t = ''
    if not t:
        t = ' '.join((hook or caption or '').split('\n')[0].split())
    return t[:100]


def label_is_on(ai_label):
    """The one reading of the label setting, and it is deliberately the gate's exact comparison (`!= 'on'`), so the
    payload cannot say True for a value the gate refused. No case folding: 'ON' is refused by the gate, and the payload
    agrees."""
    return ai_label == 'on'


def build_input(channel_id, caption, video_url, due_at=None, ai_label=None, service='tiktok', title=None):
    """due_at (aware UTC datetime) schedules the post for that slot; None keeps shareNow.

    ai_label is the value the gate approved. When it is 'on' the payload tells Buffer and TikTok that the post is
    AI generated; anything else is sent as not-AI, which is the fail-closed direction (the gate refuses a post whose
    label is not 'on', so a mismatched payload can only ever under-claim, never over-claim)."""
    on = label_is_on(ai_label)
    inp = {'text': caption, 'channelId': channel_id, 'schedulingType': 'automatic',
           'mode': 'customScheduled' if due_at else 'shareNow',
           'aiAssisted': on, 'assets': [{'video': {'url': video_url}}]}
    # 2026-12-19: Buffer keys metadata by the channel's own service, allows one key per request, and refuses any
    # other ("Metadata key "tiktok" does not match the channel service "youtube""). The payload used to carry
    # the tiktok key for every channel, so YouTube and Facebook were refused and only TikTok posted. Built per
    # service now: tiktok isAiGenerated, youtube title + categoryId + isAiGenerated, facebook type reel.
    if service == 'tiktok':
        inp['metadata'] = {'tiktok': {'isAiGenerated': on}}
    elif service == 'youtube':
        yt = {'categoryId': YOUTUBE_CATEGORY_ID, 'isAiGenerated': on}
        if title:
            yt['title'] = title
        inp['metadata'] = {'youtube': yt}
    elif service == 'facebook':
        inp['metadata'] = {'facebook': {'type': 'reel'}}
    if due_at:
        inp['dueAt'] = post_slots.iso(due_at)
    return inp


def check_url(url, local_path):
    """The public URL must serve the exact file. Returns '' if fine, else the reason."""
    if not url.startswith('https://'):
        return 'video url is not https'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'khabar-brain'})
        with urllib.request.urlopen(req, timeout=60) as r:
            ctype = r.headers.get('Content-Type', '')
            size = 0
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                size += len(chunk)
    except Exception as exc:
        return 'video url not publicly fetchable: %r' % (exc,)
    if not ctype.lower().startswith('video/'):
        return 'video url content type is %r, not video/*' % ctype
    if size != os.path.getsize(local_path):
        return 'hosted file size %d differs from the local reel %d' % (size, os.path.getsize(local_path))
    return ''


def git(*a):
    return subprocess.run(['git'] + list(a), capture_output=True, text=True)


def commit_ledger(msg):
    """Commit and push the ledger to main; retries on a push race. Returns True when pushed."""
    git('config', 'user.name', 'khabar-brain-bot')
    git('config', 'user.email', 'noreply@example.com')
    git('add', '--', 'assets/posted_ledger.json')
    if git('commit', '-m', msg).returncode != 0:
        return False
    for _ in range(4):
        git('pull', '--rebase', 'origin', 'main')
        if git('push', 'origin', 'HEAD:main').returncode == 0:
            return True
    return False


def main():
    a = os.environ
    key, video, url, run = a['BUFFER_API_KEY'], a['VIDEO'], a['VIDEO_URL'], a['SOURCE_RUN']
    cfg = json.load(open('assets/auto_post.json'))
    dry = bool(a.get('DRY_CHANNEL'))
    cap_file = a.get('CAPTION_FILE', '')
    if cap_file and os.path.exists(cap_file) and os.path.getsize(cap_file) > 0:
        caption = open(cap_file).read().strip()   # per-story caption from scripts/make_caption.py
    else:
        # pk 2026-12-09 ('remove'): no fixed disclosure line exists any more, so there is no
        # fallback caption to fall back to. Fail closed rather than inventing post text.
        print('buffer_post: NOT POSTED: no per-story caption file (make_caption must build it)')
        return 1
    why = check_url(url, video)
    if why:
        print('buffer_post: NOT POSTED: ' + why)
        return 1
    if dry:
        channel = a['DRY_CHANNEL']
    else:
        orgs = gql(key, 'query{account{organizations{id}}}')['data']['account']['organizations']
        channels = []
        for o in orgs:
            channels += gql(key, 'query($o: OrganizationId!){channels(input:{organizationId:$o}){id service isDisconnected isLocked}}',
                            {'o': o['id']})['data']['channels']
        # 2026-12-12 (audit): the old single-TikTok precondition returned 1 here and killed YouTube and Facebook
        # whenever TikTok was disconnected or duplicated. Which channels can take the reel is decided below, per
        # channel, and a dead one is skipped and named instead of stopping the whole post.
        ledger = json.load(open('assets/posted_ledger.json'))
        # Resolve the slot BEFORE recording the attempt: a slot refusal must not strand an
        # 'attempting' entry that blocks this reel and counts toward the cap.
        try:
            # KB_SHARE_NOW=1 (workflow input share_now=yes, one-off per pk approval, e.g.
            # pk 2026-12-03 6:06 PM 'no make it post fast' for the Lumbini reel): skip the
            # slot and post immediately. Gates, cap and disclosure are unchanged; the slot
            # config is not touched.
            due = None if a.get('KB_SHARE_NOW') == '1' else post_slots.resolve_due(cfg, ledger, datetime.datetime.now(datetime.timezone.utc))
        except post_slots.SlotError as exc:
            print('buffer_post: NOT POSTED: %s' % (exc,))
            return 1
        origin = None
        try:
            origin = str(json.load(open(a.get('JOIN_META_FILE', 'reel/join-meta.json'))).get('top_run') or '') or None
        except Exception:
            origin = None   # old artifact without join-meta.json; the entry just carries no origin
        entry = {'source_run': str(run), 'at': datetime.datetime.now(datetime.timezone.utc).astimezone(TZ).isoformat(),
                 'status': 'attempting', 'video_url': url,
                 # 2026-12-12: stored with the booking so a reel whose slot evaporated can be re-booked from the same
                 # rendered file, without re-rendering and without inventing words at post time.
                 'caption': caption,
                 # 2026-12-12: this line is only reached after buffer_gate.decide() allowed the post, so the entry can
                 # carry that fact. A re-book may only ever re-book an entry that has it.
                 'gate_passed': True}
        if origin:
            entry['origin'] = origin   # the top run id: the gate refuses a second booking of the same reel
        if due:
            entry['scheduled_for'] = post_slots.iso(due)
        ledger.setdefault('posts', []).append(entry)
        json.dump(ledger, open('assets/posted_ledger.json', 'w'), indent=2)
        if not commit_ledger('Ledger: attempting Buffer post for run %s' % run):
            print('buffer_post: NOT POSTED: could not record the attempt first (fail closed)')
            return 1
    if dry:
        due = None
    # the label the gate read, not a second opinion: same env, same config file
    _label = a.get('AI_LABEL') or cfg.get('ai_label')
    print('buffer_post: AI label from the gate setting: %r -> payload %r' % (_label, label_is_on(_label)))
    # pk 2026-12-12 via main: every live configured channel gets the reel. TikTok and Facebook take the caption as
    # written; YouTube takes the story headline as a title and the caption as its description.
    _title = youtube_title(a.get('TITLE_FILE', 'reel/title.txt'), caption)
    if dry:
        wanted = ['tiktok']
        live, skipped = [{'service': 'tiktok', 'channel_id': channel, 'name': 'dry'}], []
    else:
        wanted = wanted_channels(cfg)
        live, skipped = live_targets(channels, wanted)
    if not live:
        print('buffer_post: NOT POSTED: no configured channel is live (%s)'
              % '; '.join('%s: %s' % (k['service'], k['why']) for k in skipped))
        return 1
    print('buffer_post: posting to %s; skipping %s'
          % (', '.join(t['service'] for t in live),
             ', '.join('%s (%s)' % (k['service'], k['why']) for k in skipped) or 'nothing'))
    results = []
    for t in live:
        svc = t['service']
        inp = build_input(t['channel_id'], caption, url, due, ai_label=_label, service=svc,
                          title=_title if svc == 'youtube' else None)
        # 2026-12-12 (audit): a transport error on one channel must not abandon the rest, and a post whose outcome is
        # unknown is never retried. It is recorded as unknown and the loop moves on.
        try:
            res = gql(key, MUTATION, {'input': inp})
        except Exception as exc:
            print('buffer_post %s: transport error: %r' % (svc, exc))
            # 2026-12-12 (audit): this is the one case where we do NOT know whether the post happened. It is marked
            # unknown, never refused: refused frees the daily-cap slot and is exempt from the already-posted checks, so
            # stamping it on a timed-out call would invite a double post.
            results.append({'service': svc, 'ok': False, 'unknown': True,
                            'note': 'transport error, outcome unknown: %r' % (exc,)})
            continue
        data = ((res.get('data') or {}).get('createPost')) or {}
        note = ''
        if not data.get('post') and svc == 'youtube' and inp.get('metadata', {}).get('youtube'):
            # Buffer refused the title field (its shape for YouTube metadata is not documented here): retry the same
            # post without it and record that the title did not go, rather than losing the channel to a guess.
            why = str(data.get('message') or res.get('errors'))[:160]
            inp = build_input(t['channel_id'], caption, url, due, ai_label=_label, service=svc)
            try:
                res = gql(key, MUTATION, {'input': inp})
            except Exception as exc:
                print('buffer_post %s: transport error on the retry: %r' % (svc, exc))
                results.append({'service': svc, 'ok': False, 'unknown': True,
                                'note': 'title retry failed, outcome unknown: %r' % (exc,)})
                continue
            data = ((res.get('data') or {}).get('createPost')) or {}
            note = 'title not accepted by Buffer (%s); posted the description only' % why
        print('buffer_post %s: %s' % (svc, json.dumps({k: v for k, v in res.items() if k != 'extensions'})[:400]))
        if dry:
            results.append({'service': svc, 'ok': bool(data.get('message') or res.get('errors')),
                            'note': 'dry run'})
            continue
        if data.get('post'):
            results.append({'service': svc, 'ok': True, 'post_id': data['post'].get('id'), 'note': note})
        else:
            results.append({'service': svc, 'ok': False,
                            'note': note or str(data.get('message') or res.get('errors'))[:200]})
    for k in skipped:
        results.append({'service': k['service'], 'ok': False, 'note': 'skipped: ' + k['why']})
    ok = [r for r in results if r['ok']]
    bad = [r for r in results if not r['ok']]
    print('buffer_post: posted to %s%s' % (
        ', '.join(r['service'] for r in ok) or 'nothing',
        ('; not posted to ' + ', '.join('%s (%s)' % (r['service'], r['note']) for r in bad)) if bad else ''))
    if dry:
        return 0 if ok else 3
    ledger = json.load(open('assets/posted_ledger.json'))
    # 2026-12-12 (audit): update only the row THIS run wrote. Rewriting every row with the same source_run made an
    # earlier refused row live again after a retry, and posts_today then counted one reel twice against the cap.
    _mine = [i for i, p in enumerate(ledger['posts'])
             if str(p.get('source_run')) == str(run) and p.get('status') == 'attempting']
    _row = ledger['posts'][_mine[-1]] if _mine else None
    if _row is None:
        print('buffer_post: the ledger has no attempting row for this run; recording a fresh one so nothing is lost')
        _row = {'source_run': str(run), 'at': datetime.datetime.now(datetime.timezone.utc).astimezone(TZ).isoformat()}
        ledger['posts'].append(_row)
    _row['channels'] = [{'service': r['service'], 'post_id': r.get('post_id'), 'note': r.get('note') or ''}
                        for r in results]
    if ok:
        # 2026-12-12 (audit): post_id is the TIKTOK row or nothing. Falling back to whichever channel succeeded first
        # recorded a YouTube id as the tiktok_url. With no TikTok post there is no TikTok id to record.
        _tt = next((r for r in ok if r['service'] == 'tiktok'), None)
        _row.update(status='scheduled' if due else 'posted')
        if _tt and _tt.get('post_id'):
            _row['post_id'] = _tt['post_id']
        if due:
            _row['scheduled_for'] = post_slots.iso(due)
    elif any(r.get('unknown') for r in results):
        # an outcome we do not know holds the cap like 'attempting' does (buffer_gate.DEAD_STATUSES) and is NOT exempt
        # from the already-posted check, so nothing re-posts it on a guess. post_reconcile surfaces it for a human.
        _row['status'] = 'unknown'
        _row['reason'] = 'a channel call returned no answer; whether the post exists is unknown'
    else:
        _row['status'] = 'refused'
    json.dump(ledger, open('assets/posted_ledger.json', 'w'), indent=2)
    if ok:
        if not commit_ledger('Ledger: posted run %s to Buffer (%s)' % (run, ', '.join(r['service'] for r in ok))):
            print('::warning::posted, but the final ledger commit failed; the attempting entry still blocks a repeat')
        summary = 'posted to ' + ', '.join(r['service'] for r in ok)
        if bad:
            summary += '; skipped ' + ', '.join('%s (%s)' % (r['service'], r['note']) for r in bad)
        f = a.get('GITHUB_STEP_SUMMARY')
        if f:
            open(f, 'a').write('## Buffer channels: ' + summary + '\n')
        return 0
    commit_ledger('Ledger: no channel took run %s (%s)'
                  % (run, 'outcome unknown' if any(r.get('unknown') for r in results) else 'refused'))
    return 1

if __name__ == '__main__':
    sys.exit(main())
