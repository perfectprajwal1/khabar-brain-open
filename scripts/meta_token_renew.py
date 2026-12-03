"""Refresh IG/Threads Meta tokens and sealed-box-save them back as repository secrets. No posting.
Ported from the proven km-cloud scripts/km_token_renew.py for khabar-brain-open
(pk 2026-12-03 6:55 AM: "Yes and token renws also add it", relayed by the parent agent).

No secret files/artifacts, request URLs or raw API responses are logged.
Preflight only is the default. FB Page bootstrap requires explicit manual opt-in.
Monthly schedule: 15th ~9:02 AM NPT (the IG/Threads tokens last ~60 days; monthly keeps them alive).
The WhatsApp notice is optional: without WA_* secrets it is skipped and results stay in the run log.
"""
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

EXPECTED_REPO = 'perfectprajwal1/khabar-brain-open'
ALLOWED = {'IG_TOKEN', 'THREADS_TOKEN', 'FB_PAGE_TOKEN'}


def repo():
    return os.environ.get('GITHUB_REPOSITORY', EXPECTED_REPO)


def preflight():
    return os.environ.get('PREFLIGHT_ONLY', 'true').lower() == 'true'


def bootstrap_fb():
    return os.environ.get('BOOTSTRAP_FB_PAGE', 'false').lower() == 'true'


def writer():
    return os.environ.get('META_SECRETS_PAT', '').strip()
VERSION = os.environ.get('META_API_VERSION', 'v25.0')
FB_APP_ID = os.environ.get('FB_APP_ID', '2213813046222236')
FB_PAGE_ID = os.environ.get('FB_PAGE_ID', '1404139492777541')
IG_ACCOUNT_ID = os.environ.get('IG_ACCOUNT_ID', '17841423978484959')
THREADS_USER_ID = os.environ.get('THREADS_USER_ID', '28702519189375738')
THREADS_USERNAME = os.environ.get('THREADS_USERNAME', 'khabarminutenepal')


class SafeError(Exception):
    pass


def http(url, method='GET', token='', params=None, body=None, headers=None):
    if params:
        url += '?' + urllib.parse.urlencode(params)
    h = dict(headers or {})
    if token:
        h['Authorization'] = 'Bearer ' + token
    payload = None
    if body is not None:
        payload = json.dumps(body).encode()
        h['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=payload, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            raw = r.read()
            data = json.loads(raw.decode()) if raw else {}
    except urllib.error.HTTPError as e:
        # Raw Meta/GitHub responses and URLs can reveal tokens; do not print them.
        raise SafeError('HTTP ' + str(e.code)) from None
    except Exception as e:
        raise SafeError('request uncertain: ' + type(e).__name__) from None
    if data.get('error'):
        raise SafeError('API error code ' + str(data['error'].get('code', 'unknown')))
    return data


def gh(method, suffix, body=None):
    return http('https://api.github.com/repos/' + repo() + suffix, method, writer(), body=body, headers={
        'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'})


def public_key():
    if repo() != EXPECTED_REPO:
        raise SafeError('repository identity mismatch')
    if not writer():
        raise SafeError('META_SECRETS_PAT missing')
    key = gh('GET', '/actions/secrets/public-key')
    if not key.get('key_id') or not key.get('key'):
        raise SafeError('GitHub public key not returned')
    return key


def save_secret(name, value, key):
    if name not in ALLOWED or not value:
        raise SafeError('invalid target secret')
    from nacl.public import PublicKey, SealedBox
    from nacl.encoding import Base64Encoder
    encrypted = SealedBox(PublicKey(key['key'].encode(), encoder=Base64Encoder)).encrypt(value.encode())
    data = {'encrypted_value': base64.b64encode(encrypted).decode(), 'key_id': key['key_id']}
    for attempt in range(3):
        try:
            gh('PUT', '/actions/secrets/' + name, data)
            return
        except SafeError:
            if attempt == 2:
                raise SafeError('GitHub secret save not confirmed after 3 tries; inspect run before retry') from None
            time.sleep(5)


def identity(network, token):
    if network == 'instagram':
        r = http('https://graph.instagram.com/' + VERSION + '/me', token=token, params={'fields': 'user_id,username'})
        if isinstance(r.get('data'), list) and len(r['data']) == 1:
            r = r['data'][0]
        if str(r.get('user_id') or r.get('id')) != IG_ACCOUNT_ID:
            raise SafeError('Instagram account ID mismatch')
    else:
        r = http('https://graph.threads.com/v1.0/me', token=token, params={'fields': 'id,username'})
        if str(r.get('id')) != THREADS_USER_ID or str(r.get('username', '')).lower() != THREADS_USERNAME:
            raise SafeError('Threads ID/username mismatch')
    return r


def renew(network, key):
    name = 'IG_TOKEN' if network == 'instagram' else 'THREADS_TOKEN'
    token = os.environ.get(name, '').strip()
    if not token:
        raise SafeError(name + ' missing')
    identity(network, token)
    if preflight():
        return 'identity passed; no refresh/save; write permission not proven'
    host = 'https://graph.instagram.com' if network == 'instagram' else 'https://graph.threads.com'
    grant = 'ig_refresh_token' if network == 'instagram' else 'th_refresh_token'
    # Call once. Do not re-refresh just because saving encounters an error.
    r = http(host + '/refresh_access_token', params={'grant_type': grant, 'access_token': token})
    new = r.get('access_token', '')
    try:
        expires = int(r.get('expires_in', 0))
    except (ValueError, TypeError):
        raise SafeError('refresh expiry malformed') from None
    if not new or expires <= 0:
        raise SafeError('refresh did not return a token and expiry')
    identity(network, new)
    save_secret(name, new, key)
    return 'refreshed and repository secret saved; expires_in=' + str(expires) + 's'


def bootstrap_facebook(key):
    """One-time FB_PAGE_TOKEN mint, not periodic renewal: a 1-hour FB_USER_TOKEN seed is
    exchanged for a long-lived user token, then the Page token is read and saved."""
    existing = os.environ.get('FB_PAGE_TOKEN', '').strip()
    if existing:
        page = http('https://graph.facebook.com/' + VERSION + '/me', token=existing, params={'fields': 'id,name'})
        if str(page.get('id')) != FB_PAGE_ID:
            raise SafeError('existing FB_PAGE_TOKEN belongs to a different Page')
        return 'existing FB_PAGE_TOKEN identity passed; no overwrite'
    user = os.environ.get('FB_USER_TOKEN', '').strip()
    secret = os.environ.get('FB_APP_SECRET', '').strip()
    if not user or not secret:
        raise SafeError('FB_USER_TOKEN seed or FB_APP_SECRET missing')
    long = http('https://graph.facebook.com/' + VERSION + '/oauth/access_token', params={
        'grant_type': 'fb_exchange_token', 'client_id': FB_APP_ID,
        'client_secret': secret, 'fb_exchange_token': user}).get('access_token', '')
    if not long:
        raise SafeError('long-lived user token not returned')
    page = http('https://graph.facebook.com/' + VERSION + '/' + FB_PAGE_ID, token=long,
                params={'fields': 'id,name,access_token'})
    if str(page.get('id')) != FB_PAGE_ID or not page.get('access_token'):
        raise SafeError('configured Page token unavailable; check Page role and granted scopes')
    if preflight():
        return 'bootstrap identity/scopes passed; no save'
    save_secret('FB_PAGE_TOKEN', page['access_token'], key)
    return 'long-lived Page token derived and repository secret saved'


def notice(lines):
    token = os.environ.get('WA_TOKEN', '').strip()
    pid = os.environ.get('WA_PHONE_ID', '').strip()
    to = os.environ.get('WA_TO', '').strip()
    if not token or not pid or not to:
        print('WhatsApp notice skipped: WA credentials missing')
        return False
    if not pid.isdigit():
        print('WhatsApp notice skipped: invalid sender identifier')
        return False
    text = ('Khabar-brain Meta token preflight' if preflight() else 'Khabar-brain Meta token renewal') + '\n' + '\n'.join(lines)
    try:
        r = http('https://graph.facebook.com/' + VERSION + '/' + pid + '/messages', 'POST', token,
                 body={'messaging_product': 'whatsapp', 'to': to, 'type': 'text', 'text': {'body': text}})
        if not r.get('messages'):
            raise SafeError('message acceptance not returned')
        print('WhatsApp notice accepted by API, delivery unverified')
        return True
    except Exception:
        print('WhatsApp notice not confirmed; inspect the workflow result')
        return False


def main():
    lines, failed = [], False
    try:
        key = public_key()
        print('GitHub repository public key accessible; preflight alone cannot prove Secrets write')
    except Exception as e:
        detail = str(e) if isinstance(e, SafeError) else type(e).__name__
        lines.append('FAIL: GitHub secret access (' + detail + ')')
        print(lines[-1])
        if not preflight():
            notice(lines)
        return 1
    for network in ('instagram', 'threads'):
        try:
            lines.append('OK: ' + network + ' ' + renew(network, key))
        except Exception as e:
            detail = str(e) if isinstance(e, SafeError) else type(e).__name__
            lines.append('FAIL: ' + network + ' (' + detail + '). Token may need reauthorization; check expiry/age and save access.')
            failed = True
    if bootstrap_fb():
        try:
            lines.append('OK: facebook ' + bootstrap_facebook(key))
        except Exception as e:
            detail = str(e) if isinstance(e, SafeError) else type(e).__name__
            lines.append('FAIL: facebook bootstrap (' + detail + ')')
            failed = True
    for line in lines:
        print(line)
    if preflight():
        return 1 if failed else 0
    delivered = notice(lines)
    return 1 if failed or not delivered else 0


if __name__ == '__main__':
    sys.exit(main())
