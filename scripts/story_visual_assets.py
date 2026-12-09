"""Per-story bounded visual search: reviewed local Lottie, pinned Fluent and SVG sources."""
import json,re,sys,hashlib
from pathlib import Path
from fluent_search import ROOT,select,retrieve as fluent_get
from svg_catalogue import catalog,retrieve as svg_get,credit

MAX_DOWNLOADS=3

def sprite(path,meta,root):
 from PIL import Image
 im=Image.open(path);sheet=Image.new('RGBA',(256,256*meta['frames']))
 for i in range(meta['frames']):
  im.seek(i);sheet.paste(im.convert('RGBA'),(0,i*256))
 rel='stickers/'+meta['sha256']+'.png';dest=root/'public'/rel;dest.parent.mkdir(parents=True,exist_ok=True);sheet.save(dest)
 return {'sprite':rel,'frames':meta['frames'],'durations_ms':meta['durations_ms']}

def apply(t,cache,root=ROOT):
 fluent=json.loads((root/'assets/animated/fluent/catalogue.json').read_text())['assets']
 bios=catalog('bioicons')['assets'];mojis=catalog('openmoji')['assets'];report=[];credits=[];used=set();first_openmoji=False
 for scene in t['scenes']:
  if scene.get('typography'):continue
  text=scene.get('narration','');matches=[]
  # Literal subject only, no fuzzy tags and no use of topic to override scene meaning.
  for source,entries in [('fluent',fluent),('bioicons',bios),('openmoji',mojis)]:
   for e in select(text,entries):matches.append((source,e))
  from visual_source_rules import ranked,choose
  matches=ranked(matches,bool(scene.get('icon_key')))
  options=[{'source':s,'subject':e['subject']} for s,e in matches[:4]]
  if scene.get('icon_key'):options=options[:3]+[{'source':'useAnimations','subject':scene['icon_key']}]
  chosen=choose(matches,bool(scene.get('icon_key')))
  if not chosen:
   report.append({'scene_id':scene['id'],'options':options,'status':'existing-icon' if scene.get('icon_key') else 'no-match'});continue
  source,e=chosen;key=(source,e['path'])
  if key not in used and len(used)>=MAX_DOWNLOADS:
   report.append({'scene_id':scene['id'],'options':options,'status':'download-cap-use-existing'});continue
  try:
   if source=='fluent':
    path,meta=fluent_get(e,Path(cache)/source);scene['sticker']=sprite(path,meta,root);scene.pop('svg_markup',None)
    line='Fluent emoji: Microsoft, MIT. Source: '+meta['source_url']
   else:
    raw,meta=svg_get(source,e,Path(cache)/source);scene['svg_markup']=raw;scene.pop('sticker',None);line=credit(meta)
    if source=='openmoji' and not first_openmoji:
     scene['asset_credit']='OpenMoji · CC BY-SA4.0';first_openmoji=True
  except ValueError as ex:
   # A pinned asset the safety gates reject is skipped like a no-match; the gates still reject it, the run survives.
   report.append({'scene_id':scene['id'],'options':options,'status':'asset-rejected','detail':str(ex)});continue
  scene['asset_source']=source
  scene.pop('no_icon',None);scene.pop('icon_key',None);used.add(key)
  if line not in credits:credits.append(line)
  report.append({'scene_id':scene['id'],'options':options,'selected':source,'asset':meta})
 t['visual_asset_selection']=report;t['asset_credits']=credits
 return t

if __name__=='__main__':
 p=Path(sys.argv[1]);t=apply(json.loads(p.read_text()),p.parent/'asset-cache');p.write_text(json.dumps(t,indent=2))
 # Caption is part of the output, never a posting instruction.
 (p.parent/'asset-credits.txt').write_text('\n\n'.join(t['asset_credits']))
 # The credits file opens with the card label (clean, or absent - pk 2026-12-10 via main).
 _label=t.get('card_label',t.get('topic_label',''))
 (p.parent/'caption.txt').write_text((_label+'\n\n' if _label else '')+'\n\n'.join(t['asset_credits']))
 (p.parent/'visual-asset-manifest.json').write_text(json.dumps(t['visual_asset_selection'],indent=2))
