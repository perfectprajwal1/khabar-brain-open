"""Read the Buffer queue and print each post's id, status, channel and due time. Read-only."""
import json, os, sys, urllib.request

API = 'https://api.buffer.com'


def gql(key, query, variables=None):
    body = {'query': query}
    if variables is not None:
        body['variables'] = variables
    req = urllib.request.Request(API, data=json.dumps(body).encode(), headers={
        'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key, 'User-Agent': 'khabar-brain'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


# Buffer's schema wants PostId, not String, and posts() requires an organizationId. The organization id is
# discovered first, so the reader works without anyone pasting it in.
QUERIES = [
    ('account', 'query { account { id organizations { id name } } }'),
    ('post_by_id', 'query P($id: PostId!) { post(input:{id:$id}) { ... on Post { id status dueAt sentAt channelId text } } }'),
    ('posts_all', 'query Q($org: OrganizationId!) { posts(input:{organizationId:$org}) { edges { node { id status dueAt sentAt channelId text } } } }'),
]


def main():
    key = os.environ.get('BUFFER_API_KEY', '')
    if not key:
        print('no BUFFER_API_KEY')
        return 1
    post_id = os.environ.get('BUFFER_POST_ID', '')
    org = ''
    try:
        acct = gql(key, QUERIES[0][1])
        print('== account -> %s' % json.dumps(acct)[:400])
        org = ((acct.get('data') or {}).get('account') or {}).get('organizations', [{}])[0].get('id', '')
    except Exception as e:
        print('== account -> ERROR %s: %s' % (type(e).__name__, str(e)[:200]))
    if post_id:
        try:
            r = gql(key, QUERIES[1][1], {'id': post_id})
            print('== post_by_id %s -> %s' % (post_id, json.dumps(r)[:1200]))
        except Exception as e:
            print('== post_by_id -> ERROR %s: %s' % (type(e).__name__, str(e)[:200]))
    if org:
        try:
            r = gql(key, QUERIES[2][1], {'org': org})
            print('== posts_all -> %s' % json.dumps(r)[:4000])
        except Exception as e:
            print('== posts_all -> ERROR %s: %s' % (type(e).__name__, str(e)[:200]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
