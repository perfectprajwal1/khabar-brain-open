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


QUERIES = [
    ('account', 'query { account { id organizations { id name } } }'),
    ('post_by_id', 'query P($id: String!) { post(input:{id:$id}) { ... on Post { id status dueAt sentAt channelId } } }'),
    ('posts_all', 'query { posts(input:{}) { edges { node { id status dueAt sentAt channelId } } } }'),
]


def main():
    key = os.environ.get('BUFFER_API_KEY', '')
    if not key:
        print('no BUFFER_API_KEY')
        return 1
    post_id = os.environ.get('BUFFER_POST_ID', '')
    for name, q in QUERIES:
        try:
            r = gql(key, q, {'id': post_id} if '$id' in q else None)
            print('== %s -> %s' % (name, json.dumps(r)[:1500]))
        except Exception as e:
            print('== %s -> ERROR %s: %s' % (name, type(e).__name__, str(e)[:200]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
