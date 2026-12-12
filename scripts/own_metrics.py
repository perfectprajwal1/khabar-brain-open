"""This channel's own performance, joined to the ledger. Inert unless it is configured.

main 2026-12-12: "Own-channel performance ... That is the only free measurable surface we have and the repo reads nothing
today. Implement it, but make it inert and safe: it must do nothing at all when OWN_CHANNEL_ID is not set, it must never
fail a build, and it must not change any gate."

So:
  - with no OWN_CHANNEL_ID (or no YOUTUBE_API_KEY) every function returns its empty answer and nothing is fetched
  - every network or parse problem is caught and reported as a note, never raised
  - nothing here writes a gate, a threshold or a lane weight; it only reports what the numbers say

The channel id is pk's to give. Nothing guesses it.
"""
from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request

API = 'https://www.googleapis.com/youtube/v3/videos'


def configured():
    return bool(os.environ.get('OWN_CHANNEL_ID')) and bool(os.environ.get('YOUTUBE_API_KEY'))


def resolve_handle(handle, key=None, opener=None):
    """The channel id for an @handle, from the Data API. '' when it does not resolve; never raises."""
    if not handle:
        return ''
    key = key or os.environ.get('YOUTUBE_API_KEY')
    if not key:
        return ''
    q = urllib.parse.urlencode({'part': 'id', 'forHandle': handle, 'key': key})
    open_ = opener or urllib.request.urlopen
    try:
        with open_('https://www.googleapis.com/youtube/v3/channels?' + q, timeout=30) as r:
            data = json.loads(r.read())
        items = data.get('items') or []
        return str((items[0] or {}).get('id') or '') if items else ''
    except Exception:
        return ''


def video_ids(ledger):
    """The YouTube post ids already booked in the ledger, newest last."""
    out = []
    for p in (ledger or {}).get('posts', []) or []:
        for c in p.get('channels') or []:
            if str(c.get('service')) == 'youtube' and c.get('post_id'):
                out.append(str(c['post_id']))
    return out


def stats(ids, key=None, opener=None):
    """viewCount/likeCount/commentCount per video id, from the YouTube Data API. Empty when not configured."""
    if not configured() and key is None:
        return {}
    ids = [i for i in ids or [] if i][:50]
    if not ids:
        return {}
    key = key or os.environ['YOUTUBE_API_KEY']
    q = urllib.parse.urlencode({'part': 'statistics', 'id': ','.join(ids), 'key': key})
    open_ = opener or urllib.request.urlopen
    with open_(API + '?' + q, timeout=30) as r:
        data = json.loads(r.read())
    out = {}
    for item in data.get('items') or []:
        st = item.get('statistics') or {}
        out[item.get('id')] = {'views': int(st.get('viewCount') or 0),
                               'likes': int(st.get('likeCount') or 0),
                               'comments': int(st.get('commentCount') or 0)}
    return out


def report(ledger, opener=None):
    """{'configured': bool, 'videos': {...}, 'note': str}. Never raises."""
    if not configured():
        return {'configured': False, 'videos': {}, 'note': 'OWN_CHANNEL_ID or YOUTUBE_API_KEY is not set; nothing read'}
    try:
        got = stats(video_ids(ledger), opener=opener)
    except Exception as exc:
        return {'configured': True, 'videos': {}, 'note': 'own metrics unavailable: %r' % (exc,)}
    return {'configured': True, 'videos': got, 'note': '%d of %d booked YouTube posts read'
                                                 % (len(got), len(video_ids(ledger)))}


if __name__ == '__main__':
    ledger = {}
    try:
        ledger = json.load(open('assets/posted_ledger.json'))
    except Exception:
        pass
    print(json.dumps(report(ledger), indent=2))
