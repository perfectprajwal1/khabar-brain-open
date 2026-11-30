#!/usr/bin/env python3
"""A/B voice sample for the talking pass (pk 2026-11-29: "AI reading, not talking").
A: composed verbatim lines, presenter register (the delivered Pinatubo sound).
B: talking-pass lines, friend register (the fix).
Usage: tts_sample.py --fact pinatubo --out samples"""
import argparse, json, re as _re, sys, wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'validator'))
import gemini, llm, fact_composer, talking_pass

STYLES = json.loads((HERE.parent / 'assets/voice/styles.json').read_text())

ap = argparse.ArgumentParser()
ap.add_argument('--fact', required=True)
ap.add_argument('--out', default='samples')
a = ap.parse_args()
out = Path(a.out)
out.mkdir(exist_ok=True)

F = next((x for x in json.loads((HERE.parent / 'assets/facts/fact_pack.json').read_text())['facts'] if x['id'] == a.fact), None)
assert F and F.get('claims'), 'fact not in assets/facts/fact_pack.json'
research = {'topic': F['topic'],
            'claims': [{'id': c['id'], 'text': c['text'],
                        'sources': [{'publisher': s['org'], 'url': s['url'], 'quote': s['quotes'][0]} for s in c['sources']]} for c in F['claims']]}
script = fact_composer.compose(research)
script['lines'] = script['lines'][:4]   # hook + first three body lines: a short sample
human, m, report = talking_pass.talk(script, research['claims'], llm.run, topic=research['topic'], log_path=out / 'repair-log.json')

def turns_of(ls):
    return [{'text': l['text'], 'emotion': l['emotion'], 'style': STYLES[l['emotion']]} for l in ls]

for tag, ls, reg in (('A-presenter-verbatim', script['lines'], 'presenter'), ('B-friend-talking', human['lines'], 'friend')):
    pcm, rate = gemini.speech_km(turns_of(ls), lang='en', register=reg)
    with wave.open(str(out / ('voice-%s.wav' % tag)), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
(out / 'lines.json').write_text(json.dumps({'A_lines': script['lines'], 'B_lines': human['lines'], 'talking_report': report}, indent=1, ensure_ascii=False))
print('SAMPLE OK')
