#!/usr/bin/env python3
"""Trim non-speech lead-in from the TTS voice so the hook pops inside the 1 s gate.

The 2026-12-04 Lumbini reel failed the hook-pop quality gate: the km TTS route opened
with ~1.1 s of loud breath/noise before the first word (whisper heard no words there,
spectral ZCR 0.19 vs 0.05-0.12 for speech), so the first aligned word landed at 1.18 s.
A silence filter cannot cut a loud breath. This step uses the alignment instead: when the
first aligned word starts late, it cuts the voice before it and shifts every word time,
so audio, captions, kinetic text and lip-sync all stay in sync. The trim happens before
the music mix and before the Kaggle lip-sync job, so every downstream consumer sees the
same timeline.

Generic rules, no story-specific values:
  - first word at or under MAX_LEAD_S: no cut, natural timing kept
  - first word later: cut to PAD_S before it, shift all word times by the same offset
  - first word beyond SANITY_S: do NOT cut (alignment is not trustworthy that far out);
    record the refusal and let the quality gate decide
Usage: trim_voice_lead.py WORKDIR   (reads/writes voice.wav, voice.mp3, words_aligned.json,
writes voice_lead_trim.json)
"""
import json, subprocess, sys
from pathlib import Path

MAX_LEAD_S = 0.8   # first word later than this is trimmed back
PAD_S = 0.15       # natural breath kept before the first word
SANITY_S = 3.0     # beyond this the alignment is not trusted; no cut


def duration(path):
    return float(subprocess.check_output(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)]).decode())


def trim_audio(path, offset):
    if not path.exists():
        return
    tmp = path.with_suffix('.leadtmp' + path.suffix)
    codec = ['-c:a', 'pcm_s16le'] if path.suffix == '.wav' else ['-c:a', 'libmp3lame', '-b:a', '128k']
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', '%.3f' % offset, '-i', str(path), *codec, str(tmp)], check=True)
    tmp.replace(path)


def main(workdir):
    workdir = Path(workdir)
    aligned = workdir / 'words_aligned.json'
    report = workdir / 'voice_lead_trim.json'
    words = json.loads(aligned.read_text())
    words = words if isinstance(words, list) else words.get('words', [])
    if not words:
        report.write_text(json.dumps({'offset_s': 0.0, 'note': 'no aligned words; nothing trimmed'}))
        return
    first = float(words[0]['start'])
    if first <= MAX_LEAD_S:
        report.write_text(json.dumps({'offset_s': 0.0, 'first_word_start_s': round(first, 3),
                                      'note': 'first word inside the lead budget; nothing trimmed'}))
        print('lead ok: first word at %.2fs' % first)
        return
    if first > SANITY_S:
        report.write_text(json.dumps({'offset_s': 0.0, 'first_word_start_s': round(first, 3),
                                      'note': 'first word beyond %.1fs; alignment not trusted, no cut - the hook-pop gate decides' % SANITY_S}))
        print('lead NOT trimmed: first word at %.2fs is beyond the sanity bound' % first)
        return
    offset = first - PAD_S
    for name in ('voice.wav', 'voice.mp3'):
        trim_audio(workdir / name, offset)
    for w in words:
        w['start'] = round(float(w['start']) - offset, 3)
        w['end'] = round(float(w['end']) - offset, 3)
    aligned.write_text(json.dumps(words, ensure_ascii=False, indent=1))
    report.write_text(json.dumps({'offset_s': round(offset, 3), 'first_word_start_before_s': round(first, 3),
                                  'first_word_start_after_s': round(float(words[0]['start']), 3),
                                  'note': 'non-speech lead-in cut so the hook pops inside the 1 s gate'}))
    print('lead trimmed %.2fs: first word %.2fs -> %.2fs' % (offset, first, words[0]['start']))


if __name__ == '__main__':
    main(sys.argv[1])
