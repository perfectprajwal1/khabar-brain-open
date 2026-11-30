"""Record the story a successful new-story run produced so autonomous picks never repeat it.

Reads new-story/selection.json (written by autonomous_top.py) and unions its `selected`
fact id into assets/facts/used_history.json -> completed_preview_topics. Idempotent: a
forced re-run of an already-listed fact changes nothing and exits 0. The workflow step
commits the file only when it changed.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
selection_path = ROOT / 'new-story' / 'selection.json'
history_path = ROOT / 'assets' / 'facts' / 'used_history.json'

if not selection_path.exists():
    print('no new-story/selection.json; nothing to mark')
    raise SystemExit(0)

selected = json.loads(selection_path.read_text()).get('selected')
if not selected:
    print('selection.json has no selected topic; nothing to mark')
    raise SystemExit(0)

history = json.loads(history_path.read_text())
done = history.setdefault('completed_preview_topics', [])
if selected in done:
    print(f'{selected} already recorded as used; no change')
    raise SystemExit(0)

done.append(selected)
history['last_topic'] = selected
history_path.write_text(json.dumps(history, indent=2, ensure_ascii=False) + '\n')
print(f'marked {selected} as used; completed_preview_topics is now {done}')
