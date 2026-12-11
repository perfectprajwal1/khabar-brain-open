#!/usr/bin/env python3
from reel_style import STYLE, tint_icon
"""Join a top-half content clip and a bottom-half lip-sync face clip into a 1080x1920 reel.

Usage: compose_split.py TOP.mp4 FACE.mp4 VOICE.mp3 CAPTION_TEXT OUT.mp4 [--words words.json] [--icons icons.json]
icons.json: [{"emoji": "🔍", "start": 1.0, "end": 2.5}] popup icons on the top panel (Noto Color Emoji, font path from env EMOJI_FONT).
Layout: top 1080x960 content, bottom 1080x960 face. One caption line on the seam,
Noto Sans Devanagari Bold, white words with the current spoken word in red.
words.json: [{"w": "word", "start": 0.0, "end": 0.4}, ...] from real word timings.
Without it, timings are split by word length across the voice length (approximate).
The top clip loops to the voice length. Audio is the voice only.
"""
import json, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, features

W, H = 1080, 1920
HERE = Path(__file__).resolve().parent.parent
skipv = {sys.argv[i + 1] for i, a in enumerate(sys.argv) if a in ('--words', '--icons', '--broll', '--card-audio') and i + 1 < len(sys.argv)}
args = [a for a in sys.argv[1:] if not a.startswith('--') and a not in skipv]
top, face, voice, caption, out = args[:5]
words_file = sys.argv[sys.argv.index('--words') + 1] if '--words' in sys.argv else None
icons_file = sys.argv[sys.argv.index('--icons') + 1] if '--icons' in sys.argv else None
# The panel's own audio, when the caller has it. Without it the card track is the top clip's soundtrack, which
# on the face path already contains the voice (see the guard below).
card_audio_file = sys.argv[sys.argv.index('--card-audio') + 1] if '--card-audio' in sys.argv else None
if not features.check('raqm'):
    print('WARNING: Pillow has no raqm, Devanagari shaping may be wrong', flush=True)
    _dev = any('\u0900' <= ch <= '\u097f' for ch in caption)
    if not _dev and words_file:
        _dev = any('\u0900' <= ch <= '\u097f' for ch in Path(words_file).read_text(encoding='utf-8'))
    if _dev:
        raise SystemExit('Devanagari captions need Pillow raqm shaping; refusing to render wrong text.')

dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', voice]).decode().strip())
if words_file:
    items = json.load(open(words_file))
else:
    ws = caption.split()
    tot = sum(len(w) + 1 for w in ws)
    items, t = [], 0.0
    for w in ws:
        d = dur * (len(w) + 1) / tot
        items.append({'w': w, 'start': t, 'end': t + d})
        t += d

import os
font = ImageFont.truetype(str(HERE / ('public/fonts/Mukta-ExtraBold.ttf' if os.environ.get('KB_LANG', 'en') == 'en' else 'assets/fonts/NotoSansDevanagari-Bold.ttf')), 92)
probe = ImageDraw.Draw(Image.new('RGBA', (10, 10)))
MAXW = W - 90
SP = probe.textlength(' ', font=font)


def width(ws):
    return sum(probe.textlength(x['w'], font=font) for x in ws) + SP * (len(ws) - 1)

# group words into one-line chunks that fit the width
chunks, cur = [], []
for it in items:
    if cur and width(cur + [it]) > MAXW:
        chunks.append(cur); cur = []
    cur.append(it)
if cur:
    chunks.append(cur)

frames = []  # (png, start, end)
n = 0
for ch in chunks:
    for k, active in enumerate(ch):
        img = Image.new('RGBA', (W, 220), (0, 0, 0, 0))
        dr = ImageDraw.Draw(img)
        x = (W - width(ch)) / 2
        for it in ch:
            col = (255, 40, 40, 255) if it is active else (255, 255, 255, 255)
            dr.text((x, 40), it['w'], font=font, fill=col, stroke_width=9, stroke_fill=(0, 0, 0, 255))
            x += probe.textlength(it['w'], font=font) + SP
        p = f'/tmp/cap_{n:03d}.png'
        img.save(p)
        start = active['start']
        # hold until next word starts (or chunk end) so there are no flicker gaps
        nxt = ch[k + 1]['start'] if k + 1 < len(ch) else active['end']
        frames.append((p, start, nxt))
        n += 1

popups = []
if icons_file:
    import os
    try:
        efont = ImageFont.truetype(os.environ.get('EMOJI_FONT', '/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf'), 109)
    except OSError:
        efont = None   # emoji font only needed when a Tabler PNG is missing for an icon name
    for k, ic in enumerate(json.load(open(icons_file))):
        tp = Path(__file__).resolve().parent.parent / 'assets/icons/tabler' / (str(ic.get('name', '')) + '.png')
        if tp.exists():      # Tabler Icons (MIT), outline, one brand colour (yellow) so every popup matches
            a = Image.open(tp).convert('RGBA').split()[3].resize((176, 176), Image.LANCZOS)
            im = Image.new('RGBA', (200, 188), (0, 0, 0, 0)); col = Image.new('RGBA', (176, 176), STYLE['icon']); col.putalpha(a)
            im.alpha_composite(col, (12, 6))
        else:
            if efont is None:
                continue
            im = Image.new('RGBA', (136, 128), (0, 0, 0, 0))
            ImageDraw.Draw(im).text((0, 0), ic['emoji'], font=efont, embedded_color=True)
            im = im.resize((200, 188), Image.LANCZOS)
        im = tint_icon(im)
        bg = Image.new('RGBA', (240, 228), (0, 0, 0, 0))
        ImageDraw.Draw(bg).rounded_rectangle((0, 0, 239, 227), 48, fill=(0, 0, 0, 150))
        bg.alpha_composite(im, (20, 20))
        pp = f'/tmp/icon_{k:02d}.png'; bg.save(pp); popups.append((pp, ic['start'], ic['end']))
import mix_loudness
inputs = ['-stream_loop', '-1', '-i', top, '-i', face, '-i', voice]
if card_audio_file:
    # looped, so the panel's card sounds still exist after the panel render's own length runs out
    inputs += ['-stream_loop', '-1', '-i', card_audio_file]
# The first image input. It moves when a card-audio file is added, so nothing below may hardcode 3.
BASE = 4 if card_audio_file else 3
# pk 2026-12-11 via main (GLM visual review): the card panel now carries card sounds, so the join has to carry
# them. The voice stays the master: the panel track is mixed under it at a fixed low level and the pair still
# goes through the same two-pass loudnorm, so the -18 LUFS render target does not move. A panel with no audio
# stream (an older reel, or a lite render) joins exactly as before.
CARD_INDEX = 3 if card_audio_file else 0
CARD_AUDIO = mix_loudness.has_audio(card_audio_file) if card_audio_file else mix_loudness.has_audio(top)
if CARD_AUDIO and not card_audio_file and mix_loudness.same_programme(top, voice):
    # 2026-12-11: this is the face path, where the top clip already carries the voice. Mixing it under the voice
    # doubles the voice (measured: correlation 0.95, +6.7 dB, -9.8 LUFS against a -18 target). Skip the card
    # track rather than ship a doubled voice, and say so. Pass --card-audio with the panel-only render to keep
    # the card sounds.
    print('card track skipped: the top clip carries the same programme as the voice, so mixing it would double '
          'the voice. Pass --card-audio PANEL.mp4 (the panel render before the voice mux) to keep card sounds.',
          flush=True)
    CARD_AUDIO = False
for p, _, _ in frames + popups:
    inputs += ['-loop', '1', '-i', p]
# 2026-12-11: the chain's own face path now hands over a face strip that is already in the approved
# 1080x960 look (ESRGAN-sharpened). Re-scaling and re-cropping it here would throw the sharpening away,
# so --face-prepped means the face is used as delivered and only timing/format are normalised.
PREPPED = '--face-prepped' in sys.argv
_face = ('[1:v]fps=30,setsar=1,tpad=stop_mode=clone:stop_duration=5[f];' if PREPPED else
         '[1:v]scale=1080:1080:force_original_aspect_ratio=increase,crop=1080:960:0:40,fps=30,setsar=1,tpad=stop_mode=clone:stop_duration=5[f];')
fc = ('[0:v]scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960,fps=30,setsar=1[t];'
      + _face
      + '[t][f]vstack=inputs=2[s0];')
prev = 's0'
# Optional licensed cutaways replace the face panel between talking beats.
# Main audio remains input 2, clip audio is never mixed. Captions stay visible.
if '--broll' in sys.argv:
    from broll import validate_timeline
    payload=json.load(open(sys.argv[sys.argv.index('--broll')+1]))
    if not isinstance(payload,dict) or not all(k in payload for k in ('clauses','words','candidates')):
        raise ValueError('B-roll now requires a full policy request, not an unchecked timeline')
    from broll_policy import plan as policy_plan
    policy_report=policy_plan(payload['clauses'],payload['words'],payload['candidates'],dur,payload.get('topic','general'))
    Path(out+'.broll_review.json').write_text(json.dumps(policy_report,indent=2))
    entries=validate_timeline(policy_report['clips'],dur)
    for j,e in enumerate(entries):
        idx=BASE+len(frames)+len(popups)+j
        inputs += ['-ss',str(e['offset']),'-i',e['path']]
        a,b=e['start'],e['end']
        clip_dur=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',e['path']]).decode().strip())
        if clip_dur + 0.05 < e['offset']+b-a: raise ValueError('B-roll source shorter than cutaway')
        height=1920 if e.get('layout','full')=='full' else 960
        ypos=0 if height==1920 else 960
        fc += f'[{idx}:v]scale=1080:{height}:force_original_aspect_ratio=increase,crop=1080:{height},fps=30,setsar=1,drawbox=color=0x500b25@0.08:t=fill,setpts=PTS-STARTPTS+{a}/TB[br{j}];'
        nxt=f'brout{j}'
        fc += f"[{prev}][br{j}]overlay=0:{ypos}:enable='between(t,{a},{b})':eof_action=pass[{nxt}];"
        prev=nxt
        label='Pixabay' if e.get('source')=='Pixabay' else 'Stock footage'
        if e.get('illustrative'): label+=' | Illustrative footage'
        nxt=f'brlabel{j}'
        fc += f"[{prev}]drawtext=text='{label}':fontsize=32:fontcolor=white:box=1:boxcolor=black@0.7:x=30:y=1800:enable='between(t,{a},{b})'[{nxt}];"
        prev=nxt
for i, (p, a, b) in enumerate(frames):
    nxt = f's{i+1}'
    fc += f'[{prev}][{BASE+i}:v]overlay=0:{H//2-90}:enable=\'between(t,{a:.3f},{b:.3f})\':format=auto[{nxt}];'
    prev = nxt
for j, (pp, a, b) in enumerate(popups):
    nxt = f'p{j+1}'
    fc += f"[{prev}][{BASE+len(frames)+j}:v]overlay={W-270}:40:enable='between(t,{a:.3f},{b:.3f})':format=auto[{nxt}];"
    prev = nxt
fc += f'[{prev}]format=yuv420p[v]'
if CARD_AUDIO:
    # 1.8 lifts the baked-quiet card wavs (peak -20 and -28 dBFS) to about -15 and -23 dBFS: about 12 dB under a
    # -18 LUFS voice's peaks, so a card sound is punctuation and never content. normalize=0 keeps amix from
    # halving the voice, and the pair still goes through the same two-pass loudnorm.
    fc += ';' + mix_loudness.mix_filter(CARD_INDEX)
AUDIO = '[am]' if CARD_AUDIO else '2:a'
# 2026-12-11: the gain has to be measured on the signal it is applied to. Measuring the voice and applying it to
# the mix overshot by about 8 dB and put the joined reel at -9.8 LUFS with true peak +2.7 dBTP. On the card path
# the mix is rendered once, measured, and the gain applied to the same graph.
if CARD_AUDIO:
    _mixwav = str(Path(out).with_name(Path(out).stem + '.mix.wav'))
    mix_loudness.render_mix(top, voice, dur, _mixwav, card=card_audio_file)
    _af = mix_loudness.loudnorm_filter(_mixwav)
    fc += ';[am]' + _af + '[aout]'
    AUDIO, _AF_FLAG = '[aout]', []
else:
    _af = mix_loudness.loudnorm_filter(voice)
    _AF_FLAG = ['-af', _af]
cmd = ['ffmpeg', '-y', '-v', 'error', *inputs, '-filter_complex', fc, '-map', '[v]', '-map', AUDIO, *_AF_FLAG,
       '-t', f'{dur:.3f}', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-c:a', 'aac',
       '-ar', '48000', '-ac', '2', '-movflags', '+faststart', out]
subprocess.run(cmd, check=True)
print('wrote', out, 'chunks', len(chunks), 'words', len(items))
