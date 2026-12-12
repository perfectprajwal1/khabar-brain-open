"""The Nepali voice proof: duration and pacing instead of words heard.

main 2026-12-12: "replace the word-coverage proof on the Nepali path with a duration-and-pacing proof, and keep the
English one exactly as it is ... Write it as a weaker proof than the English one, plainly, not as an equivalent."

Why: the voice is a TTS reading the script we hand it, not a human improvising. The failure the word check exists to
catch is dropped, truncated or garbled audio, and that is measurable without understanding the words. Measured on run
48947277928's audio (8 lines, 67 words, validator green): whisper small heard 0 of 8 lines, whisper medium heard 2 of 8,
and the fallback TTS take heard 0 of 8 - so the word check could not gate Nepali at all, in either direction.

What this proves and what it does not:
  proves   the whole script was read, at the expected length, without a long silent hole, without the tail cut off,
           and with somewhere on the timeline for every line.
  does not prove the words were the right words. A TTS mispronouncing a word still passes. That is the difference
           from the English check, and it is a weaker proof, deliberately.
"""
from __future__ import annotations

# Words per second of speech, measured from this channel's own Nepali takes: 67 words read in 32.6 s and 8 lines in
# 33.9 s both land near 2.05. The tolerance is wide because a delivery can be slower or faster without being wrong.
RATE_NE = 2.0
TOLERANCE = 0.25          # +-25% of the expected duration
MAX_GAP_S = 1.6           # a hole longer than this inside the read is not a sentence pause
END_TOLERANCE_S = 0.8     # the last speech must end this close to the end of the file
LINE_WORD_MIN = 1


def expected_seconds(words, rate=RATE_NE):
    return max(0.1, float(words) / float(rate))


def _silent(window_start, window_end, gaps, min_overlap=0.02):
    """True when the whole window sits inside silence (no speech of its own)."""
    for a, b in gaps:
        if a <= window_start + min_overlap and b >= window_end - min_overlap:
            return True
    return False


def proof(dur, speech_start, speech_end, gaps, lines, rate=RATE_NE, tolerance=TOLERANCE,
          max_gap_s=MAX_GAP_S, end_tolerance_s=END_TOLERANCE_S):
    """The pacing proof for a finished voice take.

    dur          total audio seconds
    speech_start first speech second
    speech_end   last speech second
    gaps         [(start, end)] silent stretches inside the speech, from silencedetect
    lines        the script lines, each with n and text
    Returns {'ok', 'problems', 'windows', 'expected_s', 'measured_s'}.
    """
    problems = []
    words = sum(len((l.get('text') or '').split()) for l in lines or [])
    exp = expected_seconds(words, rate)
    lo, hi = exp * (1 - tolerance), exp * (1 + tolerance)
    if not (lo <= dur <= hi):
        problems.append('total duration %.1fs is outside %.1fs to %.1fs for %d words at %.1f words/s'
                        % (dur, lo, hi, words, rate))

    for a, b in gaps or []:
        if (b - a) > max_gap_s:
            problems.append('silent hole %.1fs at %.1fs is longer than the %.1fs pause the read allows'
                            % (b - a, a, max_gap_s))

    if speech_end < dur - end_tolerance_s:
        problems.append('the read stops at %.1fs of %.1fs: the tail is missing' % (speech_end, dur))

    # Every line needs somewhere on the timeline. The bounds are apportioned by word count, the same way the
    # caption timeline is built, so a line with no speech in its window means its words were never read.
    windows = []
    span = max(0.01, speech_end - speech_start)
    counts = [max(LINE_WORD_MIN, len((l.get('text') or '').split())) for l in lines or []]
    total = float(sum(counts)) or 1.0
    acc = speech_start
    for l, c in zip(lines or [], counts):
        a, b = acc, acc + span * c / total
        acc = b
        windows.append({'n': l.get('n'), 'start': round(a, 2), 'end': round(b, 2)})
        if _silent(a, b, gaps or []):
            problems.append('line %s has no speech between %.1fs and %.1fs' % (l.get('n'), a, b))

    return {'ok': not problems, 'problems': problems, 'windows': windows,
            'expected_s': round(exp, 2), 'measured_s': round(dur, 2), 'words': words,
            'proof': 'duration and pacing, weaker than the English word check'}


def measure(audio_path):
    """Read the take with ffmpeg: total duration, speech start and end, and the silent stretches inside."""
    import re
    import subprocess

    def dur_of(path):
        return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                              '-of', 'csv=p=0', str(path)]).decode().strip())

    dur = dur_of(audio_path)
    sd = subprocess.run(['ffmpeg', '-v', 'info', '-i', str(audio_path), '-af', 'silencedetect=n=-38dB:d=0.18',
                         '-f', 'null', '-'], capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', sd)]
    ends = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', sd)]
    speech_start = ends[0] if starts and starts[0] < 0.05 and ends else 0.0
    speech_end = starts[-1] if len(starts) > len(ends) else dur
    gaps = [(a, b) for a, b in zip(starts, ends) if b > 0.3 and a < dur - 0.1]
    return dur, speech_start, speech_end, gaps
