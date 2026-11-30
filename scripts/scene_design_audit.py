"""Explainable pre-render scene audit. Does not certify facts, timing alignment or pixels."""
import json, math, sys
from pathlib import Path


def audit(t):
    errors, warnings, plan = [], [], []
    duration = float(t.get('duration_s', 0))
    scenes = t.get('scenes', [])
    cursor = 0.0
    for i, s in enumerate(scenes):
        sid = s.get('id', str(i))
        start = float(s.get('at_s', 0))
        end = float(s.get('end_s', scenes[i+1].get('at_s', duration) if i+1 < len(scenes) else duration))
        if not all(math.isfinite(x) for x in (start, end)) or end <= start:
            errors.append({'scene': sid, 'reason': 'invalid scene interval'})
        if abs(start-cursor) > 1/float(t.get('fps', 30)):
            errors.append({'scene': sid, 'reason': 'gap or overlap in scene coverage'})
        cursor = end
        assets = [k for k in ('typography', 'sticker', 'svg_markup', 'icon_key', 'fallback_text', 'stock_video', 'card_video') if s.get(k)]
        if not assets and s.get('no_icon') is not True:
            warnings.append({'scene': sid, 'reason': 'no explicit scene asset; inspect visual coverage gate'})
        if end-start > 10:
            warnings.append({'scene': sid, 'reason': 'long hold: inspect for meaningful internal motion'})
        text = s.get('narration', s.get('title', ''))
        if any(w in text.lower() for w in ('because', 'causes', 'releases', 'turns into')) and not s.get('typography'):
            warnings.append({'scene': sid, 'reason': 'mechanism statement: consider causal diagram rather than decorative icon'})
        plan.append({'id': sid, 'start_s': start, 'end_s': end, 'spoken_text': text,
                     'visual_kind': s.get('kind'), 'assets': assets,
                     'claim_ids': s.get('claim_ids', []), 'pixel_review': 'required'})
    if not scenes or abs(cursor-duration) > 1/float(t.get('fps', 30)):
        errors.append({'reason': 'timeline does not cover measured duration'})
    if not t.get('word_times'):
        warnings.append({'reason': 'word timings absent; caption synchrony unverified'})
    else:
        warnings.append({'reason': 'word timing presence is not proof of forced alignment; listen and inspect captions'})
    return {'ok': not errors, 'errors': errors, 'warnings': warnings, 'scenes': plan,
            'scope': 'Structural scene audit only. Evidence, asset rights, final pixels and audio need separate checks.'}


if __name__ == '__main__':
    p = Path(sys.argv[1]); report = audit(json.loads(p.read_text()))
    out = p.parent/'scene-design-audit.json'; out.write_text(json.dumps(report, indent=2))
    print('Scene design audit:', len(report['errors']), 'errors,', len(report['warnings']), 'warnings')
    if not report['ok']: raise SystemExit(1)
