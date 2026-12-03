"""Posts ONE finished reel to Meta: Facebook Page Reel, Instagram Reel, Threads video.
Runs only after scripts/buffer_gate.py allowed the reel and scripts/host_reel.sh hosted it.

Authority: pk WhatsApp 2026-12-03 6:55 AM "Yes and token renws also add it" (restore Meta posting
via the KM Poster app), relayed by the parent agent. Same safeguards as the TikTok path:
assets/auto_post.json must be enabled, the caption carries the agreed AI disclosure line verbatim,
and the daily cap (max_posts_per_day) applies per network on top of the gate's chain-wide cap.

Fail-closed, each network independent (ported from the proven km-cloud scripts/km_meta.py):
  - the hosted URL must serve the exact local file over https (scripts/buffer_post.check_url)
  - identity is verified before any create call: IG account id, Threads username, FB Page id
  - the ledger entry 'attempting' is committed to main BEFORE the create call, so a crash after
    the call can never cause a second post (assets/meta_ledger.json, keyed by source_run + network)
  - a network whose token is missing is skipped, never fabricated; a network whose previous
    attempt is uncertain ('attempting', never confirmed) is reported, never blindly reposted
  - request URLs, bodies and tokens are never logged; Meta error bodies are reduced to codes
Env: IG_TOKEN, THREADS_TOKEN, FB_PAGE_TOKEN, VIDEO, VIDEO_URL, SOURCE_RUN, CAPTION_FILE.
Exit 0 when every token-present network is accepted or already recorded; 1 otherwise, so the
workflow step (continue-on-error) shows red without failing the chain's TikTok result.
"""
import datetime
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buffer_post import check_url  # the same hosted-file proof the TikTok path uses

VERSION = os.environ.get('META_API_VERSION', 'v25.0')
FB = 'https://graph.facebook.com/' + VERSION
IG = 'https://graph.instagram.com/' + VERSION
TH = 'https://graph.threads.com/v1.0'
FB_APP_ID = os.environ.get('FB_APP_ID', '2213813046222236')       # KM Poster app
FB_PAGE_ID = os.environ.get('FB_PAGE_ID', '1404139492777541')     # Khabar Minute Page
IG_ACCOUNT_ID = os.environ.get('IG_ACCOUNT_ID', '17841423978484959')
THREADS_USER_ID = os.environ.get('THREADS_USER_ID', '28702519189375738')
THREADS_USERNAME = os.environ.get('THREADS_USERNAME', 'khabarminutenepal')
NETWORKS = ('facebook', 'instagram', 'threads')
LEDGER = 'assets/meta_ledger.json'
TZ = datetime.timezone(datetime.timedelta(hours=5, minutes=45))
SECRETS = []


class MetaError(Exception):
    pass


def clean(value):
    text = str(value)
    for secret in SECRETS:
        if secret:
            text = text.replace(secret, '***')
    return text


def request(url, token='', data=None, params=None, headers=None):
    """Never log request URLs, bodies, tokens, or raw exceptions containing them."""
    if params:
        url += '?' + urllib.parse.urlencode(params)
    h = {'Authorization': 'Bearer ' + token} if token else {}
    h.update(headers or {})
    body = None if data is None else urllib.parse.urlencode(data).encode()
    if body is not None:
        h.setdefault('Content-Type', 'application/x-www-form-urlencoded')
    req = urllib.request.Request(url, data=body, headers=h, method='GET' if data is None else 'POST')
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            response = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise MetaError('Meta HTTP ' + str(e.code)) from None
    except Exception as e:
        raise MetaError('Meta request uncertain: ' + type(e).__name__) from None
    if response.get('error'):
        raise MetaError('Meta API code ' + str(response['error'].get('code', 'unknown')))
    return response


def token_for(network):
    name = {'facebook': 'FB_PAGE_TOKEN', 'instagram': 'IG_TOKEN', 'threads': 'THREADS_TOKEN'}[network]
    return name, os.environ.get(name, '').strip()


def identity(network, token):
    """Returns (account_id, display_name). Raises before any create call on a mismatch."""
    SECRETS.append(token)
    if network == 'instagram':
        account = request(IG + '/me', token, params={'fields': 'user_id,username'})
        if isinstance(account.get('data'), list) and len(account['data']) == 1:
            account = account['data'][0]
        aid = str(account.get('user_id') or account.get('id') or '')
        if aid != IG_ACCOUNT_ID:
            raise MetaError('Instagram token identity does not match the configured account')
        return aid, account.get('username', '')
    if network == 'threads':
        account = request(TH + '/me', token, params={'fields': 'id,username'})
        if str(account.get('id')) != THREADS_USER_ID or str(account.get('username', '')).lower() != THREADS_USERNAME:
            raise MetaError('Threads token identity does not match the configured account')
        return str(account['id']), account['username']
    page = request(FB + '/me', token, params={'fields': 'id,name'})
    if str(page.get('id')) != FB_PAGE_ID:
        raise MetaError('FB_PAGE_TOKEN belongs to a different Page')
    return FB_PAGE_ID, page.get('name', '')


def threads_caption(text, disclosure):
    """Threads limit: 500 characters, and Meta counts emoji as UTF-8 bytes. Stay under 500
    total bytes (intentionally stricter), keep the AI disclosure line, never cut mid-word."""
    if len(text.encode('utf-8')) <= 500:
        return text
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    body = next((l for l in lines if l != disclosure and '#' not in l), '')
    tags = [t for t in ' '.join(lines).split() if t.startswith('#')]
    # Reserve the disclosure budget FIRST: the body is trimmed, the disclosure never is.
    disc = ('\n' + disclosure) if disclosure and disclosure not in body else ''
    room = 500 - len(disc.encode('utf-8'))
    if room <= 0:
        raise MetaError('Threads caption does not fit the local 500-byte budget; refusing to post a cut claim')
    while len(body.encode('utf-8')) > room and ' ' in body:
        body = body[:body.rfind(' ')].rstrip()
    out = body + disc
    for tag in tags:
        if len((out + ' ' + tag).encode('utf-8')) <= 500:
            out += ' ' + tag
    if len(out.encode('utf-8')) > 500:
        raise MetaError('Threads caption does not fit the local 500-byte budget; refusing to post a cut claim')
    return out


# ---------- ledger (same crash-safe pattern as scripts/buffer_post.py) ----------
def load_ledger():
    if os.path.exists(LEDGER):
        return json.load(open(LEDGER))
    return {'posts': []}


def find(ledger, run, network):
    return next((p for p in ledger.get('posts', [])
                 if str(p.get('source_run')) == str(run) and p.get('network') == network), None)


def git(*a):
    return subprocess.run(['git'] + list(a), capture_output=True, text=True)


def commit_ledger(msg):
    git('config', 'user.name', 'khabar-brain-bot')
    git('config', 'user.email', 'noreply@example.com')
    git('add', '--', LEDGER)
    if git('commit', '-m', msg).returncode != 0:
        return False
    for _ in range(4):
        git('pull', '--rebase', 'origin', 'main')
        if git('push', 'origin', 'HEAD:main').returncode == 0:
            return True
    return False


def record(run, network, state, msg, **fields):
    ledger = load_ledger()
    entry = find(ledger, run, network)
    if entry is None:
        entry = {'source_run': str(run), 'network': network}
        ledger.setdefault('posts', []).append(entry)
    entry.update(state=state, at=datetime.datetime.now(datetime.timezone.utc).astimezone(TZ).isoformat(), **fields)
    json.dump(ledger, open(LEDGER, 'w'), indent=2)
    return commit_ledger(msg)


def posts_today(ledger, network, now):
    day = now.astimezone(TZ).date().isoformat()
    return [p for p in ledger.get('posts', []) if p.get('network') == network
            and str(p.get('at', ''))[:10] == day and p.get('state') in ('attempting', 'accepted')]


# ---------- submit ----------
def wait_container(host, cid, token, field):
    for attempt in range(5):
        state = request(host + '/' + cid, token, params={'fields': field})
        status = state.get(field)
        if status == 'FINISHED':
            return
        if status in ('ERROR', 'EXPIRED', 'PUBLISHED'):
            raise MetaError('container status ' + str(status) + '; inspect before retry')
        if attempt < 4:
            time.sleep(60)
    raise MetaError('container still processing after bounded checks; ledger blocks a duplicate submission')


def submit(run, network, token, aid, text, url):
    if network == 'facebook':
        start = request(FB + '/' + aid + '/video_reels', token, data={'upload_phase': 'start'})
        vid = str(start['video_id'])
        upload = start['upload_url']
        # Never send Page credentials to an unexpected upload host.
        if urlparse(upload).scheme != 'https' or urlparse(upload).hostname != 'rupload.facebook.com':
            raise MetaError('unrecognized Facebook upload host')
        record(run, network, 'attempting', 'Meta ledger: attempting facebook upload for run %s' % run,
               container_id=vid, stage='upload')
        res = request(upload, data={}, headers={'Authorization': 'OAuth ' + token, 'file_url': url})
        if res.get('success') is not True:
            raise MetaError('Facebook hosted upload not confirmed')
        res = request(FB + '/' + aid + '/video_reels', token,
                      data={'upload_phase': 'finish', 'video_id': vid, 'video_state': 'PUBLISHED', 'description': text})
        if res.get('success') is not True:
            raise MetaError('Facebook publish request not confirmed')
        return vid
    host = IG if network == 'instagram' else TH
    edge = '/media' if network == 'instagram' else '/threads'
    data = {'media_type': 'REELS' if network == 'instagram' else 'VIDEO', 'video_url': url}
    data['caption' if network == 'instagram' else 'text'] = text
    if network == 'instagram':
        data['share_to_feed'] = 'true'
    cid = str(request(host + '/' + aid + edge, token, data=data)['id'])
    record(run, network, 'attempting', 'Meta ledger: attempting %s container for run %s' % (network, run),
           container_id=cid, stage='processing')
    wait_container(host, cid, token, 'status_code' if network == 'instagram' else 'status')
    pid = str(request(host + '/' + aid + ('/media_publish' if network == 'instagram' else '/threads_publish'),
                      token, data={'creation_id': cid})['id'])
    return pid


def post_network(run, network, url, caption, disclosure, cap, now):
    name, token = token_for(network)
    if not token:
        print('meta_post %s: SKIPPED: %s secret is not set on this repo' % (network, name))
        return True
    ledger = load_ledger()
    old = find(ledger, run, network)
    if old and old.get('state') == 'accepted':
        print('meta_post %s: SKIPPED: already accepted (post id recorded)' % network)
        return True
    if old and old.get('state') == 'attempting':
        print('meta_post %s: NOT POSTED: a previous attempt was never confirmed; inspect container %s, no blind retry'
              % (network, old.get('container_id')))
        return False
    if len(posts_today(ledger, network, now)) >= cap:
        print('meta_post %s: NOT POSTED: daily cap of %d posts reached' % (network, cap))
        return False
    try:
        aid, display = identity(network, token)
        text = threads_caption(caption, disclosure) if network == 'threads' else caption
        if not record(run, network, 'attempting', 'Meta ledger: attempting %s post for run %s' % (network, run)):
            print('meta_post %s: NOT POSTED: could not record the attempt first (fail closed)' % network)
            return False
        pid = submit(run, network, token, aid, text, url)
        record(run, network, 'accepted', 'Meta ledger: posted run %s to %s' % (run, network), post_id=pid)
        print('meta_post %s: ACCEPTED as %s (Meta id=%s)' % (network, display, pid))
        return True
    except Exception as e:
        print('meta_post %s: FAILED: %s' % (network, clean(e)))
        return False


def main():
    a = os.environ
    run, url, video = a.get('SOURCE_RUN', ''), a.get('VIDEO_URL', ''), a.get('VIDEO', '')
    cfg = json.load(open('assets/auto_post.json'))
    if cfg.get('enabled') is not True:
        print('meta_post: NOT POSTED: auto upload is switched off (assets/auto_post.json)')
        return 1
    disclosure = (cfg.get('caption') or '').strip()
    cap_file = a.get('CAPTION_FILE', '')
    caption = disclosure
    if cap_file and os.path.exists(cap_file) and os.path.getsize(cap_file) > 0:
        caption = open(cap_file).read().strip()
    if not disclosure or disclosure not in caption:
        print('meta_post: NOT POSTED: caption is missing the agreed AI disclosure line')
        return 1
    why = check_url(url, video)
    if why:
        print('meta_post: NOT POSTED: ' + why)
        return 1
    cap = int(cfg.get('max_posts_per_day', 3))
    now = datetime.datetime.now(datetime.timezone.utc)
    ok = [post_network(run, n, url, caption, disclosure, cap, now) for n in NETWORKS]
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
