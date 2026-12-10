"""Adapt passed brain output to a simple truthful text-first top visual test."""
import json,sys,subprocess
from pathlib import Path
R=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(R/'engine'))
from scene_timeline import build_timeline
from auto_typography import apply_auto_text
from card_labels import clean_label, fact_numbers
p=Path('new-story');v=json.loads((p/'validation.json').read_text())
if not v['ok']:raise SystemExit('Draft rejected')
lines=json.loads((p/'script_humanized.json').read_text())['lines']
# aligned to the real voice when present; the char-count estimate desynced cards from audio (2026-11-29)
_wa=p/'words_aligned.json';words=json.loads((_wa if _wa.exists() else p/'words.json').read_text());research=json.loads((p/'research.json').read_text());research=json.loads((p/'research.json').read_text())
dur=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(p/'voice.wav')]))
from preview_policy import enabled
if dur<30 and not enabled():raise SystemExit('New-story voice must be at least30 seconds; no silent padding')
_body=[l for l in lines if l.get('role') not in ('hook','takeaway')]   # main 2026-12-10: every body card carries a kicker
_nb=len(_body); _bidx={l['n']:k+1 for k,l in enumerate(_body)}
scenes=[]
for i,line in enumerate(lines):
 ws=[w for w in words if w['line']==line['n']]
 if not ws:raise SystemExit('Missing line timing')
 title=line['text'].strip()
 # Preserve original whole sentence as caption/detail, never invent extra fact.
 # The old counter numbered every line, so a re-hook or a glue line shipped as a fact
 # ('FACT 2 OF 4', run 48418238855). A line with no verified claim carries no number now.
 eyebrow='THE FACT' if line.get('role')=='hook' else 'YOUR TURN' if line.get('role')=='takeaway' else ('FACT %d OF %d'%(_bidx[line['n']],_nb) if _nb else '')
 scenes.append(dict(id='s'+str(i),at_s=0 if i==0 else ws[0]['start'],kind='icon',title=title,detail=line['text'],narration=line['text'],eyebrow=eyebrow,no_icon=True,visual_intent={'kind':'text'},claim_ids=line.get('claims',[]),evidence_locked=bool(line.get('claims')),kinetic_role='hook' if i==0 else 'final' if i==len(lines)-1 else 'key' if i==1 else None))
# pk 2026-12-10 via main: optional sticker on the hook and up to two fact cards, never on every card.
import card_stickers
_stickers=card_stickers.attach(scenes)
t=build_timeline(dict(duration_s=dur,fps=30,topic=research['topic'],auto_text=True,word_times=words,scenes=scenes))
t=apply_auto_text(t)
if not t['scenes'][0].get('typography'):
 if not enabled():raise SystemExit('Opening kinetic text required; exact hook did not meet safe fit/timing rules')
 t['preview_warnings']=['Opening typography fit/timing warning: complete spoken text retained as regular caption; review required']
t['topic_label']=research['topic']  # story topic, not the hook line, on every card (main 2026-11-29 frame review)
# What a viewer READS at the top of the card (pk 2026-12-10 via main): a short clean phrase, or
# nothing. Run 48418238855 printed a cut sentence there on every frame. The full topic stays in
# topic_label for stock search and the visual coverage gate.
# main 2026-12-10 frame review: the approved video and the posted reel show nothing top-right, so the
# drawn label is off. topic_label stays for stock search and the coverage gate; card_label is what the
# panel draws, and an empty string means nothing is drawn.
t['card_label']=''
# pk 2026-11-26 frame review: no duplicated sentence across headline/card/footer,
# and the header label must match the story, not the pack topic. The footer detail
# repeats the headline verbatim when both came from the same spoken line; drop it.
def _norm(x):return ' '.join((x or '').lower().split())
for _s in t['scenes']:
 if _norm(_s.get('detail'))==_norm(_s.get('title')):_s['detail']=''
cv=p/'card_visual.json'
if cv.exists():
 sys.path.insert(0,str(R/'scripts'))
 from card_scene import add_card_scene
 slot=add_card_scene(t,json.loads(cv.read_text()),words)
 if slot:
  print('Designed card scene: %.1fs tail slot' % slot)
 else:
  t.setdefault('preview_warnings',[]).append('Designed card skipped: free tail after the last word is under %.1fs' % 3.0)
(p/'timeline.json').write_text(json.dumps(t,indent=2))
