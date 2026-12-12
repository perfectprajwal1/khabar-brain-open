"""What the Buffer account is actually connected to. Read-only: no post, no schedule, no mutation.

main 2026-12-12: pk connected the Facebook page and reconnected YouTube in Buffer himself, so the gate has to be told
what it publishes to instead of assuming TikTok. This prints the truth from the API; it never posts.
"""
import json
import os
import sys
import urllib.request

API = 'https://api.buffer.com/graphql'


def gql(key, query, variables=None):
    body = json.dumps({'query': query, 'variables': variables or {}}).encode()
    req = urllib.request.Request(API, data=body, headers={
        'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key})
    return json.loads(urllib.request.urlopen(req, timeout=45).read())


def channels(key):
    """[(service, name, id, disconnected, locked)] across every organization on the account."""
    out = []
    orgs = gql(key, 'query{account{organizations{id name}}}')['data']['account']['organizations']
    for o in orgs:
        res = gql(key, 'query($o: OrganizationId!){channels(input:{organizationId:$o})'
                       '{id name service isDisconnected isLocked}}', {'o': o['id']})
        for c in res['data']['channels']:
            out.append({'org': o.get('name'), 'id': c['id'], 'service': c.get('service'), 'name': c.get('name'),
                        'disconnected': bool(c.get('isDisconnected')), 'locked': bool(c.get('isLocked'))})
    return out


def main():
    key = os.environ.get('BUFFER_API_KEY') or ''
    if not key:
        print('no BUFFER_API_KEY in the environment')
        return 1
    try:
        got = channels(key)
    except Exception as exc:
        print('buffer channels unavailable: %r' % (exc,))
        return 1
    live = [c for c in got if not c['disconnected'] and not c['locked']]
    print('connected channels: %d of %d' % (len(live), len(got)))
    for c in got:
        print('  %-12s %-40s %s%s%s' % (c['service'], (c['name'] or '')[:40], c['id'],
                                        ' DISCONNECTED' if c['disconnected'] else '',
                                        ' LOCKED' if c['locked'] else ''))
    print('services live: ' + ', '.join(sorted({str(c['service']) for c in live})) or 'none')
    return 0


if __name__ == '__main__':
    sys.exit(main())
