"""Fail closed when a top-panel scene would use unrelated fallback artwork.

This checks coverage and explicit topic scope, not visual quality or truth.
"""
import json
from pathlib import Path


def review(timeline):
    errors = []
    icons = timeline.get('icons', {})
    topic = timeline.get('topic_label', timeline.get('topic', '')).lower()
    for scene in timeline.get('scenes', []):
        sid = scene.get('id', '?')
        if scene.get('typography') or scene.get('no_icon') is True or scene.get('sticker') or scene.get('fallback_text') or scene.get('stock_video') or scene.get('card_video'):
            continue
        kind = scene.get('kind')
        if kind == 'icon':
            if not scene.get('svg_markup') and not (scene.get('icon_key') and scene['icon_key'] in icons):
                errors.append({'scene_id': sid, 'reason': 'No explicit visual asset: renderer would use unrelated planet fallback'})
        elif kind in ('hook', 'steps'):
            if not any(word in topic for word in ('thunder', 'lightning')):
                errors.append({'scene_id': sid, 'reason': 'Thunder-specific diagram used outside its reviewed topic'})
        elif kind in ('orbit', 'diagram'):
            errors.append({'scene_id': sid, 'reason': 'No reviewed generic diagram implementation'})
        elif kind not in ('metric', 'compare', 'stamp', 'source'):
            errors.append({'scene_id': sid, 'reason': 'Unsupported scene kind'})
    if not timeline.get('scenes'):
        errors.append({'reason': 'No scenes'})
    return {'ok': not errors, 'errors': errors, 'scope': 'Visual coverage only, not semantic or pixel approval'}


if __name__ == '__main__':
    p = Path('new-story')
    result = review(json.loads((p / 'timeline.json').read_text()))
    (p / 'visual-preflight.json').write_text(json.dumps(result, indent=2))
    if not result['ok']:
        raise SystemExit('Visual coverage rejected: no render until scene assets are explicitly supplied')
