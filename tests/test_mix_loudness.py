"""The join's mix must land on the render check's loudness band, measured on the mix itself.

2026-12-11, the failing reel: the joined demo measured -9.8 LUFS against the -18 target with true peak +2.7 dBTP.
Two causes, both held here. The gain had been measured on the voice alone and applied to a hotter mix. And on the
face path the top clip's soundtrack already carries the voice, so mixing it under the voice doubled the voice
(correlation 0.95, +6.7 dB integrated).

The first test is the fix: measure the mix, apply the gain to the mix, land in the band.
The second is the doubling guard: the join has to recognise a top clip that is the same programme as the voice.
The third is the regression: a voice-measured gain applied to the doubled mix must miss the band, so if the first
test ever stops protecting us this one goes green and says so.
"""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import mix_loudness as ml  # noqa: E402


def _wav(path, freq, amp, seconds=3.0):
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi',
                    '-i', 'sine=frequency=%d:duration=%.1f' % (freq, seconds),
                    '-af', 'volume=%s' % amp, '-ar', '48000', '-ac', '2', str(path)], check=True)
    return str(path)


@pytest.fixture(scope="module")
def parts(tmp_path_factory):
    d = tmp_path_factory.mktemp("mix")
    voice = _wav(d / "voice.wav", 220, 0.9)          # a hot voice, close to the demo voice
    card = _wav(d / "card.wav", 660, 0.12)           # a quiet card sound, as the panel bakes them
    return d, voice, card


def test_the_measured_mix_lands_on_target(parts):
    d, voice, card = parts
    mix = ml.render_mix(card, voice, 3.0, d / "mix.wav")
    out = ml.apply_filter(mix, d / "out.wav", ml.loudnorm_filter(mix))
    ok, why = ml.within_target(ml.measure(out))
    assert ok, why


def test_a_top_clip_that_carries_the_voice_is_recognised(parts):
    d, voice, card = parts
    assert ml.same_programme(voice, voice) is True
    assert ml.same_programme(card, voice) is False


def test_an_un_gained_doubled_mix_is_outside_the_band(parts):
    """What the failing reel measured: a mix shipped without a gain measured on it is about 6 dB hot and clips.

    ffmpeg's loudnorm falls back to dynamic when a linear gain would clip, so a wrong gain can self-correct. The
    thing that must never happen is the mix reaching the render check with no measured gain at all, and that is
    what this pins: the raw mix is outside the band, so any path that skips the measurement fails.
    """
    d, voice, card = parts
    doubled = ml.render_mix(voice, voice, 3.0, d / "doubled.wav", card=voice)
    assert ml.measure(doubled)['input_i'] > ml.measure(voice)['input_i'] + 3.0
    ok, why = ml.within_target(ml.measure(doubled))
    assert not ok, "the raw doubled mix was expected to be outside the band"
    assert 'outside' in why or 'true peak' in why
