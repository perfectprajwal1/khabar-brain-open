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


def run_all(video, loudness=True, expect_size=None):
    problems = []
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
    return problems


if __name__ == '__main__':
    video = sys.argv[1]
    expect = None
    if '--expect-size' in sys.argv:
        expect = sys.argv[sys.argv.index('--expect-size') + 1]
    out_path = sys.argv[3] if len(sys.argv) > 3 and sys.argv[2] == '--json' else None
    problems = run_all(video, expect_size=expect)
    report = {'video': video, 'ok': not problems, 'problems': problems}
    if out_path:
        open(out_path, 'w').write(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    if problems:
        raise SystemExit('render checks failed: ' + '; '.join(problems))
