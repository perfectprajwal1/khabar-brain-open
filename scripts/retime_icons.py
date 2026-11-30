#!/usr/bin/env python3
"""Retime popup icons from the real (whisper-aligned) word timings.

brain.py builds icons.json from the ESTIMATED letter-count words.json, but the
join overlays captions from words_aligned.json. When the two disagree, popups
lead or lag the voice. This rewrites each popup's start/end against the aligned
words, using the same line rules brain.py used: popup starts with the line's
first word and ends at the line end + 0.3 s, capped at start + 2.5 s.

Usage: retime_icons.py words.json words_aligned.json icons.json
Fails open (exit 0, loud message): wrong popup timing is cosmetic, a broken
join is not. Writes icons_retime_report.json next to icons.json.
"""
import json, sys
from pathlib import Path

if len(sys.argv) != 4:
    print('usage: retime_icons.py words.json words_aligned.json icons.json'); sys.exit(0)
w_est_p, w_al_p, ic_p = map(Path, sys.argv[1:4])
for p in (w_est_p, w_al_p, ic_p):
    if not p.exists():
        print('ICON RETIME SKIPPED: missing %s' % p.name); sys.exit(0)

est = json.loads(w_est_p.read_text())
al = json.loads(w_al_p.read_text())
icons = json.loads(ic_p.read_text())
if not isinstance(icons, list) or not icons:
    print('ICON RETIME SKIPPED: no popups'); sys.exit(0)
if len(est) != len(al):
    print('ICON RETIME SKIPPED: %d estimated vs %d aligned words' % (len(est), len(al))); sys.exit(0)

# words.json and words_aligned.json share word order and the 'line' field.
line_end = {}
for k, w in enumerate(al):
    ln = (est[k].get('line') or w.get('line'))
    if ln is not None:
        line_end[ln] = max(line_end.get(ln, 0.0), w['end'])

shifts = []
for ic in icons:
    s = float(ic.get('start', 0.0))
    # nearest estimated word index to the popup's estimated start
    k = min(range(len(est)), key=lambda i: abs(est[i]['start'] - s))
    ln = est[k].get('line') or al[k].get('line')
    new_start = al[k]['start']
    new_end = min(line_end.get(ln, new_start + 2.2) + 0.3, new_start + 2.5)
    shifts.append(abs(new_start - s))
    ic['start'], ic['end'] = round(new_start, 3), round(new_end, 3)

tmp = ic_p.with_suffix('.json.tmp')
tmp.write_text(json.dumps(icons, ensure_ascii=False, indent=1))
tmp.replace(ic_p)
rep = {'retimed': len(icons), 'max_shift_s': round(max(shifts), 3) if shifts else 0.0,
       'mean_shift_s': round(sum(shifts) / len(shifts), 3) if shifts else 0.0}
(ic_p.parent / 'icons_retime_report.json').write_text(json.dumps(rep, indent=1))
print('ICON RETIME OK: %d popups, mean shift %.2fs, max %.2fs' % (rep['retimed'], rep['mean_shift_s'], rep['max_shift_s']))
