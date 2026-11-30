"""Build the motion timeline the top-panel renderer reads.

Input: duration_s, optional fps, word_times, and a list of scenes (id, at_s or
start_anchor, kind, title, optional typography). Output: the same payload with
scenes sorted and given end_s, plus motion_beats (one small cue every 1.5 to 2.0 s).
Nothing here invents facts or assets.
"""
import re

KIND_CUE = {'hook': 'hook_snap', 'metric': 'counter_tick', 'compare': 'bar_wipe', 'orbit': 'orbit_sweep',
            'steps': 'step_reveal', 'stamp': 'stamp_hit', 'source': 'source_ping', 'diagram': 'diagram_trace',
            'icon': 'icon_ping'}
FILLER_CUES = ['icon_ping', 'underline_sweep', 'camera_nudge', 'accent_ring']
STEP_SECONDS = [1.68, 1.78, 1.72, 1.82]
EFFECTS = ('pop', 'scale', 'slide', 'dance')


def _words(text):
    return re.findall(r'[a-z0-9]+', str(text).lower())


def _num(value, name):
    try:
        out = float(value)
    except (TypeError, ValueError):
        raise ValueError('%s must be a number' % name) from None
    if out < 0:
        raise ValueError('%s cannot be negative' % name)
    return out


def _normalise_words(raw):
    out = []
    for w in raw or []:
        out.append({'text': w.get('text', w.get('word', w.get('w', ''))),
                    'start_s': w.get('start_s', w.get('start')),
                    'end_s': w.get('end_s', w.get('end'))})
    return out


def _find_anchor(anchor, words):
    want = _words(anchor)
    if not want:
        raise ValueError('start_anchor must contain words')
    flat = []
    for w in words:
        for tok in _words(w.get('text', '')):
            flat.append((tok, w['start_s']))
    hits = [i for i in range(len(flat) - len(want) + 1) if [t for t, _ in flat[i:i + len(want)]] == want]
    if len(hits) != 1:
        raise ValueError('start_anchor %r matched %d times; make it unique or provide at_s' % (anchor, len(hits)))
    return float(flat[hits[0]][1])


def _check_typography(spec):
    if not isinstance(spec, dict) or spec.get('effect') not in EFFECTS:
        raise ValueError('typography effect must be pop, scale, slide or dance')
    lines = spec.get('lines')
    if not isinstance(lines, list) or not 1 <= len(lines) <= 3 or any(
            not isinstance(t, str) or not t.strip() or len(t) > 24 for t in lines):
        raise ValueError('typography needs 1-3 nonempty lines, at most 24 characters each')
    count = sum(len(t.split()) for t in lines)
    if count > 8:
        raise ValueError('typography needs at most 8 words')
    onsets = spec.get('word_at_s')
    if onsets is not None:
        ok = (isinstance(onsets, list) and len(onsets) == count
              and all(isinstance(t, (int, float)) and 0 <= t <= 5 for t in onsets)
              and onsets == sorted(onsets))
        if not ok:
            raise ValueError('word_at_s must have one increasing local onset per word, 0-5 seconds')
    if spec.get('accent_line', 0) not in range(len(lines)):
        raise ValueError('typography accent_line is out of range')


def _prepare_scene(index, raw, words):
    scene = dict(raw)
    scene['id'] = str(scene.get('id', 'scene-%d' % (index + 1)))
    if scene.get('at_s') is None:
        anchor = str(scene.get('start_anchor', '')).strip()
        if not anchor or not words:
            raise ValueError('scene %s needs at_s or start_anchor plus word_times' % scene['id'])
        scene['at_s'] = _find_anchor(anchor, words)
    scene['at_s'] = round(_num(scene['at_s'], 'scenes[%d].at_s' % index), 3)
    scene['kind'] = str(scene.get('kind', 'icon'))
    if scene['kind'] not in KIND_CUE:
        raise ValueError('unknown scene kind %r in %s' % (scene['kind'], scene['id']))
    if not scene.get('title'):
        raise ValueError('scene %s needs a title' % scene['id'])
    if scene.get('typography') is not None:
        _check_typography(scene['typography'])
    return scene


def _beats(scenes, duration):
    beats = []
    t = 0.0
    n = 0
    while t < duration - 0.05:
        current = scenes[0]
        for s in scenes:
            if s['at_s'] <= t:
                current = s
        on_scene_start = n == 0 or abs(t - current['at_s']) < 0.02
        cue = KIND_CUE[current['kind']] if on_scene_start else FILLER_CUES[(n - 1) % len(FILLER_CUES)]
        # Motion stays in the graphic lane so it never covers the headline, number or citation.
        beats.append({'at_s': round(t, 3), 'scene_id': current['id'], 'cue': cue,
                      'target': current.get('motion_target', 'graphic')})
        t += STEP_SECONDS[n % len(STEP_SECONDS)]
        n += 1
    return beats


def validate_timeline(tl):
    duration = float(tl['duration_s'])
    beats = tl['motion_beats']
    if not beats or beats[0]['at_s'] != 0:
        raise ValueError('motion_beats must begin at 0.0 seconds')
    last = None
    for b in beats:
        at = float(b['at_s'])
        if at >= duration or (last is not None and at <= last):
            raise ValueError('motion beats must be strictly increasing and inside the reel')
        if last is not None and not 1.5 <= at - last <= 2.0:
            raise ValueError('motion event gap is %.2fs; expected 1.5 to 2.0s' % (at - last))
        last = at
    if duration - last > 2.0:
        raise ValueError('the final motion event is more than 2 seconds before the end')


def build_timeline(payload):
    duration = _num(payload.get('duration_s'), 'duration_s')
    fps = int(payload.get('fps', 30))
    if not 24 <= fps <= 60:
        raise ValueError('fps must be between 24 and 60')
    raw_scenes = payload.get('scenes')
    if not isinstance(raw_scenes, list) or not raw_scenes:
        raise ValueError('scenes must be a non-empty list')
    words = _normalise_words(payload.get('word_times'))
    scenes = sorted((_prepare_scene(i, s, words) for i, s in enumerate(raw_scenes)), key=lambda s: s['at_s'])
    if scenes[0]['at_s'] != 0:
        raise ValueError('the first scene must start at 0.0 seconds')
    if scenes[-1]['at_s'] >= duration:
        raise ValueError('the last scene must start before duration_s')
    for i, s in enumerate(scenes):
        end = scenes[i + 1]['at_s'] if i + 1 < len(scenes) else duration
        if end <= s['at_s']:
            raise ValueError('scene %s has no visible duration' % s['id'])
        s['end_s'] = round(end, 3)
    out = dict(payload)
    out.update(duration_s=duration, fps=fps, topic=payload.get('topic', ''), word_times=words,
               scenes=scenes, motion_beats=_beats(scenes, duration))
    validate_timeline(out)
    return out
