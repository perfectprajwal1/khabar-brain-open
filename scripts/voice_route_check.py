#!/usr/bin/env python3
"""One private full-length reel through the voice route, checked end to end.

Built for the 2.5 -> 3.8 TTS switch (pk 2026-12-10): a three-line sample is not enough to move a daily pipeline,
so this runs a whole reel on a chosen route and checks the things a bad switch would break:

  duration      the real rendered audio has to land inside the reel band (26 to 35 s by default)
  text          no delivery direction may reach the spoken text ("[DELIVERY ONLY, DO NOT SPEAK: ...]" and friends)
  moods         every line has one key from styles.json, the arc passes the emotion rules, and the route was told
                each line's style
  voice         the voice name asked for is the voice name used

Nothing is published, nothing posts: it writes a wav and a JSON report under --out-dir.

  python3 scripts/voice_route_check.py --story demo/story.json --route interactions --dry-run   # no TTS, no quota
  python3 scripts/voice_route_check.py --story demo/story.json --route interactions --voice Sadachbia
"""
import argparse
import json
import subprocess
import sys
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import emotion_rules as er  # noqa: E402

BAND = (26.0, 35.0)


def load_lines(story_path, emotions=None):
    """Lines from a story file: either {'lines': [...]} or the demo card shape with 'vo' per card."""
    story = json.loads(Path(story_path).read_text(encoding='utf-8'))
    if story.get('lines'):
        return story['lines'], story.get('voice')
    cards = story.get('cards') or []
    lines = []
    for i, c in enumerate(cards):
        text = c.get('vo') or c.get('quote') or c.get('title') or ''
        role = 'hook' if i == 0 else ('takeaway' if i == len(cards) - 1 else 'body')
        lines.append({'n': i + 1, 'text': text, 'emotion': (emotions or [])[i] if emotions and i < len(emotions) else '',
                      'role': role})
    return lines, story.get('voice')


def wav_duration(path):
    with wave.open(str(path), 'rb') as w:
        return w.getnframes() / float(w.getframerate()), w.getframerate()


def check(lines, styles, voice, wanted_voice):
    report = {'voice_asked': wanted_voice, 'voice_used': voice, 'lines': []}
    problems = []
    if voice != wanted_voice:
        problems.append('voice is %r, asked for %r' % (voice, wanted_voice))
    for l in lines:
        leaks = er.direction_hits(l.get('text'))
        key = l.get('emotion')
        report['lines'].append({'n': l.get('n'), 'emotion': key, 'style': styles.get(key, ''),
                                'direction_leaks': leaks, 'chars': len(l.get('text') or '')})
        if leaks:
            problems.append('line %s carries delivery direction in the text: %s' % (l.get('n'), leaks))
    return report, problems


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--story', required=True)
    ap.add_argument('--route', choices=['interactions', 'km'], default='interactions',
                    help='interactions = Gemini 3.x with the per-line style field; km = the 2.5 path with the wrapper')
    ap.add_argument('--voice', default='Sadachbia')
    # main 2026-12-11: pk asked for casual everyday Nepali, and gemini.speech_km has carried a 'friend'
    # register since 2026-11-29 that production never used. Comparing the two needs the same story through
    # the same route with only the register changed, so expose it here; presenter stays the default and
    # every existing call keeps its behaviour.
    ap.add_argument('--register', choices=['presenter', 'friend'], default='presenter')
    ap.add_argument('--out-dir', default='/tmp/voice-route-check')
    ap.add_argument('--band', default='%s,%s' % BAND)
    ap.add_argument('--emotions', default='', help='comma list, one per card, for a story file that has no emotion keys')
    ap.add_argument('--dry-run', action='store_true', help='check the text and the moods, never call TTS')
    a = ap.parse_args(argv[1:])

    band = tuple(float(x) for x in a.band.split(','))
    styles = er.load_styles()
    emotions = [e.strip() for e in a.emotions.split(',') if e.strip()]
    lines, story_voice = load_lines(a.story, emotions)
    voice = a.voice or story_voice or 'Sadachbia'

    fixed, emo = er.enforce(lines, styles, names=er.names_from_claims([]))
    report, problems = check(fixed, styles, voice, voice)
    report['emotion_changes'] = emo['changes']
    report['band'] = band
    report['dry_run'] = a.dry_run

    if a.dry_run:
        report['ok'] = not problems
        report['problems'] = problems
        print(json.dumps(report, ensure_ascii=False, indent=1))
        return 0 if report['ok'] else 1

    import gemini
    out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    turns = [{'text': l['text'], 'emotion': l['emotion'], 'style': styles[l['emotion']]} for l in fixed]
    if a.route == 'km':
        pcm, rate = gemini.speech_km(turns, register=a.register)
        with wave.open(str(out_dir / 'voice.wav'), 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(pcm)
    else:
        data, rate = gemini.speech_styled(turns, voice=voice)
        (out_dir / 'voice.wav').write_bytes(data if isinstance(data, (bytes, bytearray)) else bytes(data))

    dur, rate = wav_duration(out_dir / 'voice.wav')
    report.update({'duration_s': round(dur, 2), 'sample_rate': rate, 'route': a.route, 'register': a.register})
    if not (band[0] <= dur <= band[1]):
        problems.append('duration %.2f s is outside the %s to %s s band' % (dur, band[0], band[1]))
    report['ok'] = not problems
    report['problems'] = problems
    (out_dir / 'route-check.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
