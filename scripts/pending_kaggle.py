"""Reads join-meta.json files downloaded into <dir>/<join run id>/ and prints the top run id whose newest join
run (by join run id, higher = newer) ended with no reel. Prints nothing when every top run already has a reel."""
import json
import os
import sys


def dropped(path):
    # A top run pk dropped stays dropped: the collector never re-collects its pending Kaggle
    # session and the reel never posts (pk 2026-12-05 via main: the diatom reel of join
    # 47516221384 got no hold-or-post word, so it is dropped, not cancelled, not deleted).
    if not path or not os.path.exists(path):
        return set()
    try:
        d = json.load(open(path))
    except Exception:
        return set()
    return {str(t) for t in d.get('top_runs', [])}


def pending(root, drops_path=None):
    skip = dropped(drops_path)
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
    return [t for t, (_, reel) in sorted(newest.items(), key=lambda kv: kv[1][0]) if not reel and t not in skip]


if __name__ == '__main__':
    out = pending(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    if out:
        print(out[0])
