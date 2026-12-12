"""Final-video render checks (pk 2026-11-26 frame review + Claude's C09-C21 design).

Deterministic ffmpeg/fontTools measurements on the finished reel, no model:
- black: no black stretch over 0.2 s (blackdetect)
- freeze: no frozen stretch over 2.5 s (freezedetect)
- silence: no silence over 1.2 s (silencedetect)
- loudness: integrated loudness and true peak inside the mix target
- glyphs: every caption codepoint exists in the caption font (fontTools)

Each check returns a list of problems; empty means pass. CLI runs them all on one
video and exits non-zero on any problem, so the workflow can gate on it.
"""
import json
import os
import re
import subprocess
import sys


def _ffmpeg_measure(video, vf=None, af=None):
    cmd = ['ffmpeg', '-hide_banner', '-nostats', '-i', str(video)]
    if vf:
        cmd += ['-vf', vf]
    if af:
        cmd += ['-af', af]
    cmd += ['-f', 'null', '-']
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    return proc.stderr


def check_black(video, max_s=0.2):
    out = _ffmpeg_measure(video, vf='blackdetect=d=%s:pix_th=0.10' % max_s)
    return ['black stretch: ' + m for m in re.findall(r'(black_start:\s*\S+ black_end:\s*\S+ black_duration:\s*\S+)', out)]


def check_freeze(video, max_s=2.5):
    out = _ffmpeg_measure(video, vf='freezedetect=n=-60dB:d=%s' % max_s)
    return ['frozen stretch starting at ' + m for m in re.findall(r'freeze_start:\s*(\S+)', out)]


def check_silence(video, max_s=1.2):
    out = _ffmpeg_measure(video, af='silencedetect=n=-50dB:d=%s' % max_s)
    problems = []
    for m in re.finditer(r'silence_start:\s*(\S+)[\s\S]{0,600}?silence_end:\s*(\S+)', out):
        problems.append('silence %ss -> %ss' % (m.group(1), m.group(2)))
    return problems


def check_size(video, expect):
    """Exact frame size, e.g. '1080x960' for top-half previews, '1080x1920' for joined finals."""
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                          'stream=width,height', '-of', 'csv=p=0', str(video)],
                         capture_output=True, text=True, timeout=60)
    parts = out.stdout.strip().rstrip(',').split(',')[:2]
    got = 'x'.join(parts)
    if got != expect:
        return ['frame size %s, expected %s' % (got, expect)]
    return []


def check_audio_present(video, min_mean_db=-40.0):
    """Real audio, not a silent/muted track (the delivered-onion-video defect)."""
    out = _ffmpeg_measure(video, af='volumedetect')
    m = re.search(r'mean_volume:\s*(-?[\d.]+) dB', out)
    if not m:
        return ['audio: no measurable audio stream']
    mean = float(m.group(1))
    if mean < min_mean_db:
        return ['audio mean %.1f dB is digital silence (min %.1f)' % (mean, min_mean_db)]
    return []


def check_loudness(video, target_i=-18.0, tol_i=1.5, max_tp=-1.5):
    """First-pass loudnorm measurement of the FINISHED file (target matches the
    workflow's mix: loudnorm=I=-18:TP=-1.5)."""
    out = _ffmpeg_measure(video, af='loudnorm=I=%s:TP=%s:LRA=11:print_format=json' % (target_i, max_tp))
    m = re.search(r'\{[^{}]*"input_i"[^{}]*\}', out, re.S)
    if not m:
        return ['loudness: measurement failed']
    data = json.loads(m.group(0))
    problems = []
    i, tp = float(data['input_i']), float(data['input_tp'])
    if abs(i - target_i) > tol_i:
        problems.append('loudness %.1f LUFS outside %.1f +/- %.1f' % (i, target_i, tol_i))
    if tp > max_tp:
        problems.append('true peak %.1f dBTP above %.1f (clipping risk)' % (tp, max_tp))
    return problems


def check_glyphs(text, font_path):
    """Every codepoint in text must exist in the font's cmap (catches tofu before
    render; matters most for Devanagari caption fonts)."""
    from fontTools.ttLib import TTFont
    cmap = TTFont(font_path).getBestCmap()
    missing = sorted({ch for ch in text if not ch.isspace() and ord(ch) not in cmap})
    if missing:
        return ['font %s missing %d glyphs: %s' % (font_path, len(missing), ''.join(missing)[:40])]
    return []


def _frame_stats(video, t, crop, size=(320, 320)):
    """Colour statistics of one frame at time t, cropped (W:H:X:Y) and area-scaled to size.

    Two numbers matter here: the plain channel means, and the chroma of the colourful pixels only
    (mean R-B where the pixel is not near-grey). The second one is the one that catches a channel
    swap: a purple face inside a neutral newspaper background barely moves the plain means, which is
    exactly why a plain-mean version of this check let the purple reel through.

    No numpy on purpose: render_checks runs with the standard library plus fontTools only.
    """
    vf = (('crop=' + crop + ',') if crop else '') + 'scale=%d:%d:flags=area' % size
    cmd = ['ffmpeg', '-v', 'error', '-ss', str(t), '-i', str(video), '-frames:v', '1',
           '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    raw = subprocess.run(cmd, capture_output=True, timeout=180).stdout
    px = size[0] * size[1]
    if len(raw) < px * 3:
        return None
    raw = raw[:px * 3]
    s = 0.0
    n = 0
    for i in range(0, px * 3, 3):
        r, g, b = raw[i], raw[i + 1], raw[i + 2]
        if max(r, g, b) - min(r, g, b) > 20:      # a colourful pixel, not the neutral paper
            s += r - b
            n += 1
    return {'mean': (sum(raw[0::3]) / px, sum(raw[1::3]) / px, sum(raw[2::3]) / px),
            'chroma': (s / n) if n else 0.0, 'coloured': n}


def check_colour(video, source, reel_crop='1080:960:0:960', src_crop=None, samples=6,
                 swap_margin=6.0, drift_tol=25.0, max_reported=4):
    """The reel's face must carry the source's colours, not a channel-swapped version of them.

    2026-12-10: the full Real-ESRGAN pass shipped a purple face and every other check passed. The
    frames pass flipped the model output to BGR before PIL wrote it, so the 65% ESRGAN half had red
    and blue swapped while the 35% lanczos half stayed correct: a tint, not an inversion, which is
    why nothing noticed.

    reel_crop is W:H:X:Y inside the reel (default the bottom half, where a joined face sits);
    src_crop is the matching crop of the source frame (None = the whole source frame).
    """
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of',
                          'csv=p=0', str(video)], capture_output=True, text=True, timeout=60)
    try:
        dur = float(out.stdout.strip())
    except ValueError:
        return ['colour: cannot read the reel duration']
    problems = []
    for i in range(samples):
        t = dur * (i + 1) / (samples + 1)
        rs = _frame_stats(video, t, reel_crop)
        ss = _frame_stats(source, t, src_crop)
        if not rs or not ss:
            continue
        if (abs(ss['chroma']) >= swap_margin and abs(rs['chroma']) >= swap_margin
                and (ss['chroma'] > 0) != (rs['chroma'] > 0)):
            problems.append('colour at %.1fs: red and blue look swapped (source R-B %+.1f over %d '
                            'colourful px, reel R-B %+.1f over %d)'
                            % (t, ss['chroma'], ss['coloured'], rs['chroma'], rs['coloured']))
        drift = max(abs(rs['mean'][k] - ss['mean'][k]) for k in range(3))
        if drift > drift_tol:
            problems.append('colour at %.1fs: a channel mean is %.1f levels off (source %.0f/%.0f/%.0f, '
                            'reel %.0f/%.0f/%.0f)' % (t, drift, ss['mean'][0], ss['mean'][1],
                                                      ss['mean'][2], rs['mean'][0], rs['mean'][1],
                                                      rs['mean'][2]))
        if len(problems) >= max_reported:
            break
    return problems


def _duration(video):
    """Reel duration in seconds, or None."""
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of',
                          'csv=p=0', str(video)], capture_output=True, text=True, timeout=60)
    try:
        return float(out.stdout.strip())
    except ValueError:
        return None


def frame_ink_max(path, y0=110, y1=846):
    """Rightmost text-ink column in one rendered frame, in pixels from the left edge."""
    from PIL import Image  # noqa: PLC0415

    im = Image.open(path).convert('RGB')
    w, h = im.size
    px = im.load()
    worst = 0
    for y in range(max(0, y0), min(h, y1), 2):
        for x in range(w - 1, -1, -1):
            r, g, b = px[x, y]
            if (r > 200 and g > 200 and b > 200) or (r > 200 and 110 <= g <= 205 and b < 100):
                worst = max(worst, x)
                break
    return worst


def check_ink(video, max_x=1008, samples=24, y0=110, y1=846):
    """Fail the run when text ink crosses the safe margin on any sampled frame.

    main 2026-12-11: a card's headline rendered to x=1079 on a 1080px frame and every check passed it, because none
    looked at where the ink lands. Ink means near-white type or brand gold; bright footage can report a false
    positive, which is why the message names the column and the second.
    """
    import tempfile  # noqa: PLC0415

    dur = _duration(video)
    if not dur:
        return ['cannot read the reel duration for the ink check']
    worst = (0, 0.0)
    with tempfile.TemporaryDirectory() as td:
        for i in range(samples):
            t = dur * i / samples
            out = '%s/f%02d.png' % (td, i)
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '%.3f' % t, '-i', str(video), '-frames:v', '1',
                            '-vf', 'scale=1080:-2', out], capture_output=True, text=True)
            if not os.path.exists(out):
                continue
            x = frame_ink_max(out, y0=y0, y1=y1)
            if x > worst[0]:
                worst = (x, t)
    if worst[0] > max_x:
        return ['text ink reaches x=%d at %.1fs; the safe margin ends at %d (a Devanagari conjunct inks wider than '
                'its advance width)' % (worst[0], worst[1], max_x)]
    return []


def _frame_size(video):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                          'stream=width,height', '-of', 'csv=p=0', str(video)],
                         capture_output=True, text=True).stdout.strip().split(',')
    return int(out[0]), int(out[1])


def check_face_settle(video, crop='1080:960:0:960', window_s=1.0, ratio=2.5, samples=24):
    """The face panel must be settled in its first second (Claude review via main 2026-12-11).

    The lipsync render ramps for its first second: the head arrives at a different size and slides into place, so
    frame 0 does not match the face that holds for the rest of the reel. Invisible in a still, obvious in motion.
    Measured as the peak frame-to-frame difference inside the face crop over the first second against the median
    over a later window of the same length.
    """
    import tempfile  # noqa: PLC0415

    from PIL import Image, ImageChops  # noqa: PLC0415

    dur = _duration(video)
    if not dur or dur < 3:
        return ['cannot read the reel duration for the face-settle check']
    step = window_s / samples
    with tempfile.TemporaryDirectory() as td:
        def diffs(start):
            vals = []
            prev = None
            for i in range(samples):
                out = '%s/f%d_%d.png' % (td, int(start * 1000), i)
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '%.3f' % (start + i * step), '-i', str(video),
                                '-frames:v', '1', '-vf', 'crop=%s,scale=270:240' % crop, out],
                               capture_output=True, text=True)
                if not os.path.exists(out):
                    return None
                im = Image.open(out).convert('L')
                if prev is not None:
                    d = ImageChops.difference(prev, im)
                    vals.append(sum(d.getdata()) / float(d.size[0] * d.size[1]))
                prev = im
            return vals

        opening = diffs(0.0)
        settled = diffs(min(dur / 2.0, max(2.0, dur - window_s - 0.2)))
    if not opening or not settled:
        return ['cannot sample the face panel for the face-settle check']
    ordered = sorted(settled)
    median = ordered[len(ordered) // 2]
    peak = max(opening)
    # a perfectly still face has a median of ~0, where a ratio means nothing: use an absolute floor instead
    limit = ratio * median if median >= 0.5 else 2.0
    if peak > limit:
        return ['the face panel is not settled in its first second: frame-to-frame change peaks at %.2f against a '
                'settled median of %.2f (limit %.1fx)' % (peak, median, ratio)]
    return []


def run_all(video, loudness=True, expect_size=None, colour=None, face_crop='1080:960:0:960', face_only=False, no_face=False):
    problems = []
    if face_only:
        if not face_crop:
            # the raw render is measured whole: it has no type panel and no caption band to exclude
            w, h = _frame_size(video)
            face_crop = '%d:%d:0:0' % (w, h)
        # main 2026-12-11: the raw lipsync render is the file the silence-pad fix targets, so it gets the
        # face-settle check on its own, without the size, loudness or ink checks that belong to a joined reel.
        for p in check_face_settle(video, crop=face_crop):
            problems.append('face: ' + p)
        return problems
    for name, fn in [('black', check_black), ('freeze', check_freeze), ('silence', check_silence),
                     ('audio', check_audio_present)]:
        for p in fn(video):
            problems.append('%s: %s' % (name, p))
    if expect_size:
        for p in check_size(video, expect_size):
            problems.append('size: ' + p)
    if loudness:
        for p in check_loudness(video):
            problems.append('loudness: ' + p)
    for p in check_ink(video):
        problems.append('ink: ' + p)
    # main 2026-12-12: "the check is called face-settle and it is measuring a render that has no face in it ... the
    # fix is to put it where it belongs rather than to change the hook style pk approved." The top-only render has no
    # face panel, and its hook headline rises by design, so the face-settle check runs only on the renders that carry
    # the panel: the raw lipsync render (--face-only) and the joined reel. The limit and the check itself are untouched.
    if not no_face:
        for p in check_face_settle(video, crop=face_crop):
            problems.append('face: ' + p)
    if colour:
        source, reel_crop, src_crop = colour
        for p in check_colour(video, source, reel_crop=reel_crop, src_crop=src_crop):
            problems.append(p)
    return problems


if __name__ == '__main__':
    video = sys.argv[1]
    expect = None
    if '--expect-size' in sys.argv:
        expect = sys.argv[sys.argv.index('--expect-size') + 1]
    colour = None
    if '--color-source' in sys.argv:
        colour = (sys.argv[sys.argv.index('--color-source') + 1],
                  sys.argv[sys.argv.index('--color-crop') + 1] if '--color-crop' in sys.argv else '1080:960:0:960',
                  sys.argv[sys.argv.index('--color-source-crop') + 1] if '--color-source-crop' in sys.argv else None)
    out_path = sys.argv[3] if len(sys.argv) > 3 and sys.argv[2] == '--json' else None
    # 2026-12-11: the joined face check samples the face panel only. Its default used to take the whole bottom
    # half, which includes the caption band, so a moving caption could fail a face that was settled.
    face_only = '--face-only' in sys.argv
    # a render with no face panel in it (the top-only file) is judged by the checks it already has
    no_face = '--no-face' in sys.argv
    face_crop = (sys.argv[sys.argv.index('--face-crop') + 1] if '--face-crop' in sys.argv
                 else (None if face_only else '1080:600:0:1100'))
    problems = run_all(video, expect_size=expect, colour=colour, face_crop=face_crop,
                       face_only=face_only, no_face=no_face)
    report = {'video': video, 'ok': not problems, 'problems': problems}
    if out_path:
        open(out_path, 'w').write(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    if problems:
        raise SystemExit('render checks failed: ' + '; '.join(problems))
