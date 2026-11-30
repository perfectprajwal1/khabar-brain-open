"""Attach one reviewed native-frame crying reaction only on literal crying wording."""
import json,re,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent

def apply(t,root=ROOT):
 m=json.loads((root/'assets/animated/fluent/manifest.json').read_text())
 if hashlib.sha256((root/'assets/animated/fluent/crying-face.png').read_bytes()).hexdigest()!=m['sha256']:raise ValueError('Sticker hash mismatch')
 matches=[s for s in t['scenes'] if not s.get('typography') and re.search(r'\b(cry|crying|tears|tear up)\b',s.get('narration',''),re.I) and not re.search(r"\b(not|never|without|doesn't)\b",s.get('narration',''),re.I)]
 if matches:
  s=matches[-1];s['sticker']={k:m[k] for k in ['sprite','frames','durations_ms']};s.pop('no_icon',None)
 t['sticker_selection']={'selected_scene':matches[-1]['id'] if matches else None,'source_url':m['download_url'],'license':'MIT','meaning':m['meaning']}
 return t
if __name__=='__main__':
 p=Path(sys.argv[1]);p.write_text(json.dumps(apply(json.loads(p.read_text())),indent=2))
