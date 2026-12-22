#!/usr/bin/env python3
"""Instagram, through the Meta app, for one finished brain reel.

main 2026-12-22: pk wants every reel that goes out to reach Instagram too. This is the same
route the constitution chain has been posting with since 19 Dec (scripts/meta_publish.py there):
the Instagram login token, a REELS container, a bounded poll, then media_publish. Facebook
stays on Buffer; this posts the one channel Buffer does not carry.

It runs AFTER the Buffer post and only when the gate allowed the reel and Buffer took it, so a
reel that fails a check still goes nowhere. It is a separate workflow step with
continue-on-error, so an Instagram failure can never fail the run and never touches the TikTok
post that has already gone out.

Nothing here can double-post: a receipt is written for the run before the call that can post,
and a run with a receipt is skipped. The receipt is the record; assets/posted_ledger.json is
left alone on purpose, because its rows are what the daily cap counts.

Env: IG_TOKEN, VIDEO_URL, CAPTION_FILE, SOURCE_RUN. No token means nothing to do, and that is
said plainly rather than failed.
"""
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = os.environ.get('META_API_VERSION', 'v25.0')
FB = 'https://graph.facebook.com/' + VERSION
IG = 'https://graph.instagram.com/' + VERSION
PAGE_ID = os.environ.get('FB_PAGE_ID', '').strip() or '1404139492777541'
IG_USERNAME = os.environ.get('IG_USERNAME', 'khabarminutenepal')
RECEIPTS = ROOT / 'assets' / 'meta_receipts'
TIMEOUT = 60
POLL_TRIES = 40
POLL_SLEEP = 15


class MetaError(Exception):
    pass


def redact(text):
    return str(text).replace('\n', ' ')[:300]


def request(url, token, data=None, params=None):
    """One call. The token travels in the query on a read and in the body on a write."""
    query = dict(params or {})
    body = dict(data or {})
    method = 'POST' if data is not None else 'GET'
    if token:
        (body if method == 'POST' else query)['access_token'] = token
    if query:
        url += ('&' if '?' in url else '?') + urllib.parse.urlencode(query)
    payload = urllib.parse.urlencode(body).encode() if body else None
    req = urllib.request.Request(url, data=payload, method=method,
                                 headers={'User-Agent': 'khabar-brain'})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.loads(r.read().decode('utf-8') or '{}')
    except urllib.error.HTTPError as exc:
        text = exc.read().decode('utf-8', 'replace')
        try:
            err = json.loads(text).get('error') or {}
        except ValueError:
            err = {}
        raise MetaError(redact(err.get('message') or text)) from None
    except (urllib.error.URLError, TimeoutError) as exc:
        raise MetaError(redact('network: %s' % exc)) from None


def receipt_path(run):
    return RECEIPTS / ('%s-instagram.json' % run)


def receipt(run, **fields):
    RECEIPTS.mkdir(parents=True, exist_ok=True)
    path = receipt_path(run)
    data = {}
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except ValueError:
            data = {}
    data.update(fields)
    data['at'] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def page_identity(token):
    me = request(FB + '/me', token, params={'fields': 'id,name'})
    if str(me.get('id')) == PAGE_ID:
        return {'id': PAGE_ID, 'name': str(me.get('name') or ''), 'token': token}
    try:
        acc = request(FB + '/me/accounts', token, params={'fields': 'id,name', 'limit': 100})
    except MetaError:
        acc = {}
    pages = acc.get('data') or []
    pick = next((p for p in pages if str(p.get('id')) == PAGE_ID), None)
    if pick is None and len(pages) == 1:
        pick = pages[0]
    page_id = str(pick.get('id')) if pick else PAGE_ID
    ptok = str(request(FB + '/' + page_id, token,
                       params={'fields': 'access_token'}).get('access_token') or '')
    if not ptok:
        raise MetaError('Page %s found but no Page token: the token lacks pages permissions'
                        % page_id)
    return {'id': page_id, 'name': str((pick or {}).get('name') or ''), 'token': ptok}


def instagram_identity(token):
    """Who the token speaks for, and the host, id and token to publish with."""
    if token.startswith('IG'):
        me = request(IG + '/me', token, params={'fields': 'id,username'})
        aid, name = str(me.get('id') or ''), str(me.get('username') or '')
        if not aid:
            raise MetaError('the Instagram token answers no account id')
        if name and name.lower() != IG_USERNAME.lower():
            raise MetaError('the Instagram token belongs to %s, not %s' % (name, IG_USERNAME))
        return {'host': IG, 'id': aid, 'name': name, 'token': token,
                'via': 'Instagram login (IGAA)'}
    me = request(FB + '/me', token, params={'fields': 'id,name'})
    uid = str(me.get('id') or '')
    if not uid:
        raise MetaError('the Facebook token answers no user id')
    try:
        request(FB + '/' + uid + '/media', token, params={'fields': 'id', 'limit': 1})
        return {'host': FB, 'id': uid, 'name': '', 'token': token,
                'via': 'Facebook login (EAA), an Instagram account itself'}
    except MetaError:
        pass
    page = page_identity(token)
    res = request(FB + '/' + page['id'], page['token'],
                  params={'fields': 'instagram_business_account{id}'})
    iga = str((res.get('instagram_business_account') or {}).get('id') or '')
    if not iga:
        raise MetaError('no instagram_business_account on Page %s' % page['id'])
    return {'host': FB, 'id': iga, 'name': page.get('name') or '', 'token': page['token'],
            'via': 'Facebook login (EAA), Page %s' % page['id']}


def permalink(who, media_id):
    try:
        res = request(who['host'] + '/' + str(media_id), who['token'],
                      params={'fields': 'permalink,timestamp'})
        return str(res.get('permalink') or '')
    except MetaError:
        return ''


def publish_instagram(who, caption, url):
    host, aid, ptoken = who['host'], who['id'], who['token']
    container = request(host + '/' + aid + '/media', ptoken,
                        data={'media_type': 'REELS', 'video_url': url,
                              'caption': caption, 'share_to_feed': 'true'})
    cid = str(container.get('id') or '')
    if not cid:
        raise MetaError('no container id in the answer')
    print('instagram: container %s, polling until it is ready' % cid)
    for _ in range(POLL_TRIES):
        state = request(host + '/' + cid, ptoken, params={'fields': 'status_code'})
        code = str(state.get('status_code') or '')
        if code == 'FINISHED':
            break
        if code in ('ERROR', 'EXPIRED'):
            raise MetaError('container %s' % code)
        time.sleep(POLL_SLEEP)
    else:
        raise MetaError('container still processing after %d checks' % POLL_TRIES)
    done = request(host + '/' + aid + '/media_publish', ptoken, data={'creation_id': cid})
    pid = str(done.get('id') or cid)
    print('instagram: published, id %s %s' % (pid, permalink(who, pid)))
    return pid


def main():
    token = os.environ.get('IG_TOKEN', '').strip()
    url = os.environ.get('VIDEO_URL', '').strip()
    run = os.environ.get('SOURCE_RUN', '').strip() or 'unknown'
    caption_file = os.environ.get('CAPTION_FILE', 'reel/caption_post.txt')
    if not token:
        print('instagram: no IG_TOKEN in this repo, nothing sent (the Buffer post is untouched)')
        return 0
    if not url:
        print('instagram: no VIDEO_URL, nothing sent')
        return 1
    try:
        caption = Path(caption_file).read_text(encoding='utf-8').strip()
    except OSError as exc:
        print('instagram: no caption at %s (%s), nothing sent' % (caption_file, exc))
        return 1
    if not caption:
        print('instagram: the caption file is empty, nothing sent')
        return 1
    if receipt_path(run).is_file():
        try:
            seen = json.loads(receipt_path(run).read_text(encoding='utf-8'))
        except ValueError:
            seen = {}
        print('instagram: run %s already has a receipt (%s), not sending again'
              % (run, seen.get('stage') or '?'))
        return 0
    try:
        who = instagram_identity(token)
        print('instagram: token speaks for %s (%s) via %s'
              % (who['name'] or '?', who['id'], who['via']))
        receipt(run, stage='before_publish', url=url)
        pid = publish_instagram(who, caption, url)
    except MetaError as exc:
        print('instagram: FAILED: %s' % exc)
        receipt(run, stage='failed', url=url, error=str(exc))
        return 1
    receipt(run, stage='published', url=url, post_id=pid)
    return 0


if __name__ == '__main__':
    sys.exit(main())
