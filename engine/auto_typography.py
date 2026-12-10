"""Opt-in conservative role-based kinetic text, no model calls or rewritten claims."""
import re

def tokens(text):return re.findall(r"[a-z]+(?:'[a-z]+)?|[0-9]+|[\u0900-\u097F]+",text.lower())

def apply_auto_text(timeline):
 if not timeline.get('auto_text'):return timeline
 scenes=timeline['scenes'];report=[];candidates=[]
 if scenes:candidates.append((scenes[0],'hook'))
 key=next((s for s in scenes[1:-1] if s.get('kinetic_role')=='key'),None)
 if key:candidates.append((key,'key'))
 surprises=[s for s in scenes[1:-1] if re.search(r'\b(but|actually|yet|surprisingly)\b',s.get('narration',''),re.I)]
 if surprises and not key:candidates.append((surprises[0],'surprise'))
 if len(scenes)>1:candidates.append((scenes[-1],'final'))
 words=timeline.get('word_times',[])
 for scene,role in candidates:
  title=scene.get('title','').strip();wanted=tokens(title);heard=tokens(scene.get('narration',''))
  intent=scene.get('visual_intent',{}).get('kind')
  reason=None
  if scene.get('typography'):reason='existing authored typography preserved'
  # pk 2026-11-29 (his TikTok hook reference): the hook ALWAYS pops word by word, digits included.
  # The number/safety protection still governs key/surprise/final candidates.
  elif role!='hook' and (intent in ('number','safety','source','comparison') or scene.get('kind') in ('metric','compare','source') or re.search(r'\d|\b(five|mile|safe|warning|never|always)\b',title,re.I)):reason='protected number, safety, source or comparison keeps its explanatory visual'
  # Hook budget is wider (pk 2026-12-01: 'I need opening same as volcano'): a long spoken hook still pops
  # word by word over the stock clip; the renderer shrinks the type when there are more than 5 lines.
  elif not wanted or len(wanted)>(24 if role=='hook' else 8) or len(title)>(140 if role=='hook' else 62):reason='text exceeds readable short-phrase budget'
  elif not any(heard[i:i+len(wanted)]==wanted for i in range(len(heard)-len(wanted)+1)):reason='title is not an exact spoken phrase; no automatic rewrite'
  if reason:report.append(dict(scene_id=scene['id'],role=role,selected=False,reason=reason));continue
  # Greedy intact-word wrapping, never truncate.
  lines=[];line=''
  for word in title.split():
   if len(word)>18:reason='long word needs manual fit';break
   if len((line+' '+word).strip())>18:lines.append(line);line=word
   else:line=(line+' '+word).strip()
  if line:lines.append(line)
  if reason or len(lines)>(7 if role=='hook' else 3):report.append(dict(scene_id=scene['id'],role=role,selected=False,reason=reason or 'too many lines'));continue
  start=scene['at_s'];end=scene.get('end_s',next((s['at_s'] for s in scenes if s['at_s']>start),timeline['duration_s']))
  # Hook: match from the scene start through the rest of the voice. A tight line boundary can put the
  # hook's last word a few ms into the next scene's window (whisper snaps neighbours to one timestamp),
  # which wrongly excluded it and forced the flat-card fallback (tsunami reel 2026-12-01).
  # Other roles keep the strict scene window.
  pool=[w for w in words if w['start_s']>=start] if role=='hook' else [w for w in words if start<=w['start_s']<end]
  flat=[(t,w['start_s']) for w in pool for t in tokens(w['text'])]
  matches=[i for i in range(len(flat)-len(wanted)+1) if [t for t,_ in flat[i:i+len(wanted)]]==wanted]
  if len(matches)!=1:report.append(dict(scene_id=scene['id'],role=role,selected=False,reason='missing or ambiguous exact aligned-word timing'));continue
  onsets=[round(flat[matches[0]+i][1]-start,3) for i in range(len(wanted))]
  # A short opening can settle in 0.4s; the ending gets a full 0.55s hold.
  # Hook words pop at their spoken onsets, so a long hook needs no absolute onset cap,
  # only the settled reading hold at the end; other roles keep the 5s cap.
  required_hold=.4 if role=='hook' else .55
  if role=='hook':
   # A hook's last word may spill a beat past the cut; nudge its pop one frame inside the scene
   # (inaudible, still spoken at that moment) instead of losing the whole opening. Over 0.3s of
   # spill means the line truly does not fit its scene: keep the fallback.
   spill=onsets[-1]-(end-start-1/timeline.get('fps',30))
   if 0<spill<=0.3:onsets[-1]=round(end-start-1/timeline.get('fps',30),3)
   elif spill>0.3:report.append(dict(scene_id=scene['id'],role=role,selected=False,reason='last word spills %.2fs past the scene cut'%spill));continue
  late=False if role=='hook' else onsets[-1]>5
  # Hook pops need no minimum settled hold (the spill clamp above already keeps the last word
  # one frame inside the scene); other roles keep their reading-hold rule.
  if late or (role!='hook' and end-start-onsets[-1]+1/timeline.get('fps',30)<required_hold):
   if role=='final' and onsets[-1]<=5 and scene is scenes[-1]:
    # Add a silent final reading hold, never compress or invent spoken timing.
    extra=round(max(0,.55-(end-start-onsets[-1])),3)
    timeline['duration_s']=round(timeline['duration_s']+extra,3);scene['end_s']=round(end+extra,3)
   else:report.append(dict(scene_id=scene['id'],role=role,selected=False,reason=f'less than {required_hold}s settled reading hold (one-frame tolerance)'));continue
  scene['typography']=dict(lines=lines,effect='dance',accent_line=len(lines)-1,word_at_s=onsets)
  report.append(dict(scene_id=scene['id'],role=role,selected=True,reason='exact spoken phrase and aligned-word timings'))
 # pk 2026-11-29 (his TikTok reference: 'first the hook pops, we need same, if stock video
 # will not be there, same like that'): precompute the same word-by-word pop for every
 # scene. The renderer uses pop_text only when the scene ends up WITHOUT a stock clip;
 # scenes that found stock keep the reviewed card layout. Exact spoken phrase only, never
 # rewritten, never truncated; onsets come from the aligned voice words like the hook's.
 for scene in scenes:
  if scene.get('typography'):continue
  title=scene.get('title','').strip();wanted=tokens(title);heard=tokens(scene.get('narration',''))
  if not wanted or len(wanted)>14 or len(title)>110:continue
  if not any(heard[i:i+len(wanted)]==wanted for i in range(len(heard)-len(wanted)+1)):continue
  lines=[];line='';too_long=False
  for word in title.split():
   if len(word)>18:too_long=True;break
   if len((line+' '+word).strip())>18:lines.append(line);line=word
   else:line=(line+' '+word).strip()
  if too_long:continue
  if line:lines.append(line)
  if not lines or len(lines)>5:continue
  start=scene['at_s'];end=scene.get('end_s',next((s['at_s'] for s in scenes if s['at_s']>start),timeline['duration_s']))
  in_scene=[w for w in words if start<=w['start_s']<end]
  flat=[(tok,w['start_s']) for w in in_scene for tok in tokens(w['text'])]
  matches=[i for i in range(len(flat)-len(wanted)+1) if [tok for tok,_ in flat[i:i+len(wanted)]]==wanted]
  if len(matches)!=1:continue
  onsets=[round(flat[matches[0]+i][1]-start,3) for i in range(len(wanted))]
  if end-start-onsets[-1]<0.35:continue
  scene['pop_text']=dict(lines=lines,effect='dance',accent_line=len(lines)-1,word_at_s=onsets)
 timeline['auto_text_selection']=report
 return timeline
