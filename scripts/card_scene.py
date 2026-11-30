"""Insert the model-designed card as the final full-panel scene of the autonomous top.

pk 2026-11-26: every new story gets its own designed card. The card takes the tail of the
video, after the last spoken word. If the tail is too short, no card scene (a warning, never
a silent drop). Deterministic, no model, no network.
"""
MIN_SLOT_S = 3.0
MAX_SLOT_S = 7.0
GAP_AFTER_LAST_WORD_S = 0.5


def add_card_scene(timeline, card_visual, words):
    """timeline: the built timeline dict (mutated). card_visual: card_spec.build_visual output.
    words: word timings with 'start'/'end' (or 'end_s'). Returns the slot seconds used, or None."""
    dur = float(timeline['duration_s'])
    last_end = 0.0
    for w in words:
        end = w.get('end', w.get('end_s', w.get('start', 0)))
        if end and float(end) > last_end:
            last_end = float(end)
    start = last_end + GAP_AFTER_LAST_WORD_S
    slot = min(MAX_SLOT_S, dur - start)
    if slot < MIN_SLOT_S:
        return None
    start = dur - slot
    card_visual = dict(card_visual)
    card_visual['seconds'] = round(slot, 2)
    timeline['scenes'].append({
        'id': 'card', 'at_s': round(start, 2), 'kind': 'icon', 'title': '', 'detail': '',
        'narration': '', 'eyebrow': timeline.get('topic_label', ''),
        'visual_intent': {'kind': 'card'}, 'card_video': {'src': 'card.mp4'},
        'claim_ids': [], 'evidence_locked': True, 'kinetic_role': 'card',
    })
    timeline.setdefault('preview_warnings', [])
    return slot
