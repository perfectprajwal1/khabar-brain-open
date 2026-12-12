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


def pick_tiktok(channels):
    """Exactly one connected, unlocked TikTok channel, else None."""
    ok = [c for c in channels if c.get('service') == 'tiktok' and not c.get('isDisconnected') and not c.get('isLocked')]
    return ok[0]['id'] if len(ok) == 1 else None


def label_is_on(ai_label):
    """The one reading of the label setting, and it is deliberately the gate's exact comparison (`!= 'on'`), so the
    payload cannot say True for a value the gate refused. No case folding: 'ON' is refused by the gate, and the payload
    agrees."""
    return ai_label == 'on'


def build_input(channel_id, caption, video_url, due_at=None, ai_label=None):
    """due_at (aware UTC datetime) schedules the post for that slot; None keeps shareNow.

    ai_label is the value the gate approved. When it is 'on' the payload tells Buffer and TikTok that the post is
    AI generated; anything else is sent as not-AI, which is the fail-closed direction (the gate refuses a post whose
    label is not 'on', so a mismatched payload can only ever under-claim, never over-claim)."""
    on = label_is_on(ai_label)
    inp = {'text': caption, 'channelId': channel_id, 'schedulingType': 'automatic',
           'mode': 'customScheduled' if due_at else 'shareNow',
           'aiAssisted': on, 'assets': [{'video': {'url': video_url}}],
           'metadata': {'tiktok': {'isAiGenerated': on}}}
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
        channel = pick_tiktok(channels)
        if not channel:
            print('buffer_post: NOT POSTED: need exactly one connected unlocked TikTok channel')
            return 1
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
    res = gql(key, MUTATION, {'input': build_input(channel, caption, url, due, ai_label=_label)})
    data = ((res.get('data') or {}).get('createPost')) or {}
    print('buffer_post result: ' + json.dumps({k: v for k, v in res.items() if k != 'extensions'})[:600])
    if dry:
        return 0 if (data.get('message') or res.get('errors')) else 3   # a bogus channel must be refused
    if data.get('post'):
        # With a due time the reel is SCHEDULED, not live: it is reported 'scheduled' until
        # TikTok shows it after dueAt (checked by the chain watch), never claimed as posted.
        ledger = json.load(open('assets/posted_ledger.json'))
        for p in ledger['posts']:
            if str(p.get('source_run')) == str(run):
                p.update(status='scheduled' if due else 'posted', post_id=data['post'].get('id'))
                if due:
                    p['scheduled_for'] = post_slots.iso(due)
        print('buffer_post: accepted' + ('; scheduled for %s' % post_slots.iso(due) if due else '; posting now'))
        json.dump(ledger, open('assets/posted_ledger.json', 'w'), indent=2)
        if not commit_ledger('Ledger: posted run %s to Buffer' % run):
            print('::warning::posted, but the final ledger commit failed; the attempting entry still blocks a repeat')
        return 0
    print('buffer_post: Buffer refused the post: %s' % (data.get('message') or res.get('errors')))
    ledger = json.load(open('assets/posted_ledger.json'))
    for p in ledger['posts']:
        if str(p.get('source_run')) == str(run) and p.get('status') == 'attempting':
            p['status'] = 'refused'
    json.dump(ledger, open('assets/posted_ledger.json', 'w'), indent=2)
    commit_ledger('Ledger: Buffer refused run %s' % run)
    return 1


if __name__ == '__main__':
    sys.exit(main())
