"""Pad a second of silence in front of the lip-sync audio, then cut it off the render.

The SoulX render ramps for its first second: the head arrives at a different size and
slides into place. Joined into a reel, that ramp is a visible jump at the start of the
face panel. Feeding the model a second of silence moves the ramp into the silence, and
cutting the same second off the output leaves a render that starts already settled.

The cut offset is derived from the pad length here, so the two cannot drift apart. The
Kaggle kernel cannot import this module (it is inlined into the notebook source), so
kaggle/lipsync_template.py repeats the same two commands; tests/test_lipsync_pad.py
holds the two copies to the same numbers.
"""
from __future__ import annotations

import subprocess

PAD_S = 1.0


def pad_args(src, out, pad_s=PAD_S):
    """ffmpeg argv: write src with pad_s seconds of silence in front of it."""
    return ['ffmpeg', '-y', '-v', 'error',
            '-f', 'lavfi', '-t', '%.3f' % pad_s, '-i', 'anullsrc=r=16000:cl=mono',
            '-i', str(src),
            '-filter_complex', '[0:a][1:a]concat=n=2:v=0:a=1[a]',
            '-map', '[a]', str(out)]


def trim_args(src, out, pad_s=PAD_S):
    """ffmpeg argv: drop the leading pad_s seconds of the render.

    Re-encodes on purpose. A stream copy seeks to the nearest keyframe, which can leave
    part of the ramp in the output, and that is the defect this is here to remove.
    """
    return ['ffmpeg', '-y', '-v', 'error', '-ss', '%.3f' % pad_s, '-i', str(src),
            '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16',
            '-pix_fmt', 'yuv420p', '-an', str(out)]


def pad(src, out, pad_s=PAD_S):
    subprocess.run(pad_args(src, out, pad_s), check=True, capture_output=True, text=True)
    return out


def trim(src, out, pad_s=PAD_S):
    subprocess.run(trim_args(src, out, pad_s), check=True, capture_output=True, text=True)
    return out
