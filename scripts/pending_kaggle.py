"""Reads join-meta.json files downloaded into <dir>/<join run id>/ and prints the top run id whose newest join
run (by join run id, higher = newer) ended with no reel. Prints nothing when every top run already has a reel."""
import json
import os
import sys


def pending(root):
    newest = {}
    for rid in sorted((d for d in os.listdir(root) if d.isdigit()), key=int):
        p = os.path.join(root, rid, 'join-meta.json')
        if not os.path.exists(p):
            continue
        try:
            m = json.load(open(p))
        except Exception:
            continue
        if str(m.get('mode')) in ('push', 'collect') and str(m.get('top_run', '')).isdigit():
            newest[str(m['top_run'])] = (int(rid), bool(m.get('reel')))
    return [t for t, (_, reel) in sorted(newest.items(), key=lambda kv: kv[1][0]) if not reel]


if __name__ == '__main__':
    out = pending(sys.argv[1])
    if out:
        print(out[0])
