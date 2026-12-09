"""Pull ONE scheduled Buffer post by id (pk 2026-12-10 via main: "Pull it").

buffer_post.py books a reel into the next approved slot and the ledger records it 'scheduled'.
When that reel must not go out (run 48418238855: the card label printed a cut sentence and every
body card repeated its headline), the post has to be deleted through Buffer's own API. Deleting
is a write on pk's TikTok account, so it only ever runs from this explicit, single-post entry
point - never from the posting chain itself.

The ledger entry is marked 'pulled' (never removed: the attempt still counts toward the daily
cap, and the entry stays a record that this reel was booked once).

Env: BUFFER_API_KEY, BUFFER_POST_ID, SOURCE_RUN (optional: the ledger entry this pull closes).
"""
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import buffer_post

MUTATION = ('mutation DeletePost($input: DeletePostInput!) { deletePost(input: $input) { '
            '... on DeletePostSuccess { id } ... on VoidMutationError { message } } }')


def pull(key, post_id):
    """Deletes the post. Returns (ok, detail)."""
    res = buffer_post.gql(key, MUTATION, {'input': {'id': post_id}})
    print('buffer_pull result: ' + json.dumps({k: v for k, v in res.items() if k != 'extensions'})[:600])
    data = ((res.get('data') or {}).get('deletePost')) or {}
    if data.get('id') == post_id:
        return True, 'pulled'
    return False, str(data.get('message') or res.get('errors') or 'no DeletePostSuccess in the reply')


def main():
    a = os.environ
    post_id = (a.get('BUFFER_POST_ID') or '').strip()
    if not post_id:
        print('buffer_pull: NOT PULLED: no post id')
        return 1
    ok, detail = pull(a['BUFFER_API_KEY'], post_id)
    if not ok:
        print('buffer_pull: NOT PULLED: ' + detail)
        return 1
    run = (a.get('SOURCE_RUN') or '').strip()
    if run:
        ledger = json.load(open('assets/posted_ledger.json'))
        for p in ledger.get('posts', []):
            if str(p.get('source_run')) == run:
                p['status'] = 'pulled'
                p['pulled_at'] = datetime.datetime.now(datetime.timezone.utc).astimezone(buffer_post.TZ).isoformat()
        json.dump(ledger, open('assets/posted_ledger.json', 'w'), indent=2)
        if not buffer_post.commit_ledger('Ledger: pulled the Buffer post for run %s (pk 2026-12-10)' % run):
            print('::warning::pulled in Buffer, but the ledger commit failed; the entry still reads scheduled')
    print('buffer_pull: PULLED %s' % post_id)
    return 0


if __name__ == '__main__':
    sys.exit(main())
