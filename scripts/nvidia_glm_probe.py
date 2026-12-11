"""Probe the NVIDIA key for GLM models: list them, then make one small real call to each.

main 2026-12-11, pk's ask: is full GLM 5.3 on his key, or only Flash, and does either return usable text now? The
12-01 result was GLM 5.3 Flash coming back empty after about two minutes because it thinks into the token limit.

Read-only against the API. The key is read from NVIDIA_API_KEY and never printed.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

BASE = 'https://integrate.api.nvidia.com/v1'
KEY = os.environ.get('NVIDIA_API_KEY', '')
PROMPT = ('नेपालमा आज बिहान ६ बजे ४.८ म्याग्निच्युडको भूकम्प गयो, केन्द्रविन्दु धादिङ। '
          'यो समाचार दुई लाइनमा लेख। अरू केही नलेख।')


def _req(url, data=None, timeout=240):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, headers={
        'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json', 'Accept': 'application/json'})
    started = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode()), time.time() - started
    except urllib.error.HTTPError as e:
        return e.code, {'error': e.read().decode()[:300]}, time.time() - started
    except Exception as e:  # noqa: BLE001
        return 0, {'error': type(e).__name__ + ': ' + str(e)[:200]}, time.time() - started


def main() -> int:
    if not KEY:
        print('NO_KEY')
        return 1
    status, listing, _ = _req(BASE + '/models', timeout=60)
    ids = [m.get('id', '') for m in (listing.get('data') or [])] if status == 200 else []
    print('MODELS_HTTP %s' % status)
    glm = sorted(i for i in ids if 'glm' in i.lower())
    print('GLM_MODELS ' + json.dumps(glm, ensure_ascii=False))
    if not glm:
        print('no glm id in the catalog' + ('' if status == 200 else ': ' + json.dumps(listing)[:200]))
        return 0
    for mid in glm:
        body = {'model': mid, 'messages': [{'role': 'user', 'content': PROMPT}],
                'temperature': 0.2, 'max_tokens': 700, 'stream': False}
        st, resp, secs = _req(BASE + '/chat/completions', body)
        text = ''
        usage = {}
        if st == 200:
            try:
                text = (resp['choices'][0]['message'].get('content') or '')
                usage = resp.get('usage') or {}
            except Exception:  # noqa: BLE001
                text = ''
        print('RESULT %s http=%s wall=%.1fs empty=%s usage=%s' % (
            mid, st, secs, 'yes' if not text.strip() else 'no', json.dumps(usage)))
        print('TEXT %s %s' % (mid, json.dumps(text[:300], ensure_ascii=False)))
        if st != 200:
            print('ERR %s %s' % (mid, json.dumps(resp)[:300]))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
