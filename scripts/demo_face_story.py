#!/usr/bin/env python3
"""Build the posted-reel-style top panel for the Nepali look test.

Reads the demo story + its real per-card voice timings (public/story.json, public/timing.json),
concatenates the per-card voice into one track, and writes the same timeline.json shape the
production top renderer (dev/thunder-top) consumes. No brain, no model calls, no gates: this is
the look-test path only.
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'engine'))
from scene_timeline import build_timeline
from auto_typography import apply_auto_text

OUT = ROOT / 'new-story-demo'
OUT.mkdir(exist_ok=True)

story = json.loads((ROOT / 'public/story.json').read_text(encoding='utf-8'))
timing = json.loads((ROOT / 'public/timing.json').read_text(encoding='utf-8'))
cards = story['cards']
assert len(cards) == len(timing['cards']), (len(cards), len(timing['cards']))

# 1) one voice track, in card order, plus word times shifted onto that track
wavs = [ROOT / 'public' / c['file'] for c in timing['cards']]
listfile = OUT / 'voice_list.txt'
listfile.write_text(''.join("file '%s'\n" % w for w in wavs), encoding='utf-8')
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(listfile),
                '-c:a', 'libmp3lame', '-q:a', '2', str(OUT / 'voice.mp3')], check=True)
dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                     '-of', 'csv=p=0', str(OUT / 'voice.mp3')]))

words, scenes, at_ms = [], [], 0
for i, (card, tcard) in enumerate(zip(cards, timing['cards'])):
    for w in tcard['words']:
        words.append({'w': w['w'], 'start': round((at_ms + w['t']) / 1000, 3),
                      'end': round((at_ms + w['t'] + w['d']) / 1000, 3), 'line': i})
    text = card.get('vo') or card.get('headline') or ''
    if card['type'] == 'hook':
        eyebrow = 'THE FACT'
    elif card['type'] == 'next':
        eyebrow = 'YOUR TURN'
    else:
        eyebrow = 'FACT %d OF %d' % (i, len(cards) - 2)
    # pk 2026-12-10 via main: "sometimes art emoji sticker animations". Only the hook and two facts carry
    # one, so the panel is not decorated on every card. Tabler (MIT) glyphs live in dev/thunder-top/stickerArt.ts.
    art = {0: 'bolt', 2: 'currency-rupee', 3: 'gauge'}.get(i)
    scenes.append(dict(id='s%d' % i, at_s=round(at_ms / 1000, 3), kind='icon', title=text, detail=text,
                       no_icon=True,
                       **({'art': {'icon': art}} if art else {}),
                       narration=text, eyebrow=eyebrow, visual_intent={'kind': 'text'},
                       claim_ids=[], evidence_locked=False,
                       kinetic_role='hook' if i == 0 else 'final' if i == len(cards) - 1 else 'key'))
    at_ms += tcard['ms']

# pk 2026-12-10 via main: the posted 07:30 reel's top panel carries only the logo lockup, the rule,
# the kicker and the headline, so the demo top leaves the topic label empty ("nothing else in the panel").
payload = dict(duration_s=round(dur, 3), fps=30, topic='नेपालमा बिजुलीको मूल्य',
               topic_label='',
               auto_text=True, word_times=words, scenes=scenes)
t = build_timeline(payload)
t = apply_auto_text(t)
(OUT / 'timeline.json').write_text(json.dumps(t, ensure_ascii=False, indent=1), encoding='utf-8')
(OUT / 'words.json').write_text(json.dumps([{k: w[k] for k in ('w', 'start', 'end')} for w in words],
                                           ensure_ascii=False), encoding='utf-8')
(OUT / 'lang.json').write_text(json.dumps({'lang': 'ne'}), encoding='utf-8')
print('voice', round(dur, 2), 's;', len(words), 'words;', len(scenes), 'scenes')
for s in t['scenes']:
    print(' ', s['at_s'], s['end_s'], s.get('eyebrow'), '|', s['title'][:48])
