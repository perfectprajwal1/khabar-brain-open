"""The join's audio path, in one place so its loudness can be measured without rendering a reel.

2026-12-11: the joined demo reel measured -9.8 LUFS against the -18 target with true peak +2.7 dBTP. The cause
was here in compose_split: the two-pass loudnorm was measured on the VOICE file alone and then applied to the
MIXED stream. The mix carries the card sounds lifted by volume=1.8 and amix with normalize=0, so it is about
8 dB hotter than the voice, and a linear gain computed from the voice overshot the target by exactly that much.

The fix is to measure the thing the gain is applied to: render the mix, measure the mix, then apply. Tests in
tests/test_mix_loudness.py hold this to the render check's own numbers.
"""
from __future__ import annotations

import json
import re
import subprocess

CARD_GAIN = 1.8
TARGET_I = -18.0
TARGET_TP = -1.0
TARGET_LRA = 11.0


def has_audio(path) -> bool:
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=index',
                        '-of', 'csv=p=0', str(path)], capture_output=True, text=True)
    return bool((r.stdout or '').strip())


def mix_filter(card_index: int = 0, voice_index: int = 2) -> str:
    """The card track under the voice. A card sound is punctuation, never content, so the voice stays master."""
    return ('[%d:a]volume=%s,highpass=f=90[card];'
            '[%d:a][card]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[am]'
            % (card_index, CARD_GAIN, voice_index))


def mix_inputs(top, voice, card=None) -> list:
    """The inputs the mix filter indexes: 0 top, 1 face, 2 voice, and 3 the card file when one is given."""
    out = ['-stream_loop', '-1', '-i', str(top), '-i', str(voice)]
    if card:
        out += ['-i', str(card)]
    return out


def render_mix(top, voice, dur, dest, card=None) -> str:
    """Write the voice plus the card track to `dest` and return the path."""
    # this helper's own input order: 0 top, 1 voice, 2 card when one is given
    card_index = 2 if card else 0
    subprocess.run(['ffmpeg', '-y', '-v', 'error', *mix_inputs(top, voice, card),
                    '-filter_complex', mix_filter(card_index, 1), '-map', '[am]', '-t', '%.3f' % dur,
                    '-ar', '48000', '-ac', '2', str(dest)], check=True)
    return str(dest)


def same_programme(a, b, tol: float = 0.5) -> bool:
    """True when two files carry the same audio programme, within `tol` LUFS.

    2026-12-11: the join took the top clip's soundtrack as the card track, but on the face path that file is the
    panel with the voice already muxed over it. Mixing it under the voice doubled the voice: correlation 0.95 and
    +6.7 dB integrated, which is what put the reel at -9.8 LUFS. This check is how the join notices.
    """
    try:
        return abs(measure(a)['input_i'] - measure(b)['input_i']) <= tol
    except Exception:
        return False


def measure(path) -> dict:
    """Integrated loudness and true peak of a file, using the same filter the render check uses."""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(path),
                        '-af', 'loudnorm=I=%s:TP=%s:LRA=%s:print_format=json' % (TARGET_I, TARGET_TP, TARGET_LRA),
                        '-f', 'null', '-'], capture_output=True, text=True)
    m = re.search(r'\{[^{}]*"input_i"[^{}]*\}', r.stderr, re.S)
    if not m:
        raise RuntimeError('loudness measurement failed for %s' % path)
    d = json.loads(m.group(0))
    return {'input_i': float(d['input_i']), 'input_tp': float(d['input_tp']), 'input_lra': float(d['input_lra'])}


def loudnorm_filter(path, i: float = TARGET_I, tp: float = TARGET_TP, lra: float = TARGET_LRA) -> str:
    """A two-pass loudnorm filter measured on `path`. Falls back to one-pass if measuring fails."""
    base = 'loudnorm=I=%s:TP=%s:LRA=%s' % (i, tp, lra)
    try:
        d = measure(path)
    except Exception:
        return base
    return (base + ':measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true'
            % (d['input_i'], d['input_tp'], d['input_lra'], -70.0, 0.0))


def apply_filter(src, dest, af: str) -> str:
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(src), '-af', af, '-ar', '48000', '-ac', '2',
                    str(dest)], check=True)
    return str(dest)


def within_target(measured: dict, tol: float = 1.5) -> tuple[bool, str]:
    """The render check's own band: -18 +/- 1.5 LUFS and true peak at or under -1.5."""
    i, tp = measured['input_i'], measured['input_tp']
    if abs(i - TARGET_I) > tol:
        return False, 'loudness %.1f LUFS outside %.1f +/- %.1f' % (i, TARGET_I, tol)
    if tp > -1.5:
        return False, 'true peak %.1f dBTP above -1.5 (clipping risk)' % tp
    return True, 'ok'
