"""Edge-only spoken glue (GLM 2026-12-05 lever 2; pk 10:04 PM 'Yes I like it' via main,
whitelist and rules exactly as proposed and approved).

A fixed whitelist of content-free spoken connectors attached ONLY at body-line edges:
never inside a quoted slice, so the quoted core stays one contiguous verbatim span and
quote-support, digit and drift checks see the core unchanged (strip_edge_glue recovers
it exactly). Approved rules: body lines only (never hook, re-hook, fixed or sign-off);
at most one glue piece per line; never two glued lines in a row; glue words count toward
the 75-95 word cap and the 15-word one-breath line cap; no meaningful adverbs. pk can
strike words from the whitelist later - removing one only stops future use.
"""
import zlib

# The approved whitelist, verbatim. Start pieces attach as '<piece> <line>'; end pieces
# attach as '<line minus its final period>, <piece>'.
GLUE_START = ('So,', 'But', 'And', 'Now,', 'Look,', "Here's the thing:", 'Get this:', 'Turns out,')
GLUE_END = ('though.', 'you know?', 'right?')

MAX_TOTAL_WORDS = 95   # spoken_contract long-form band top; glue counts toward it
MAX_LINE_WORDS = 15    # one breath, talking_pass hard keep


def _wc(text):
    return len(text.split())


def strip_edge_glue(text):
    """Remove one approved edge-glue piece, restoring the original line exactly."""
    t = text
    for g in GLUE_START:
        if t.startswith(g + ' '):
            return t[len(g) + 1:]
    for g in GLUE_END:
        suffix = ', ' + g
        if t.endswith(suffix):
            return t[:-len(suffix)] + '.'
    return t


def decorate(lines, topic=''):
    """Attach whitelisted edge glue to up to 3 spread-out body lines, in place.
    Deterministic per topic (same fact gets the same decoration). Skips anything that
    would break an approved rule; fewer than 3 glued lines is a valid outcome."""
    bodies = [i for i, l in enumerate(lines) if l.get('role') == 'body' and l.get('claims')]
    if len(bodies) < 3:
        return lines
    seed = zlib.crc32(topic.encode()) if topic else 0
    total = sum(_wc(l.get('text', '')) for l in lines)
    slots = (bodies[0], bodies[len(bodies) // 2], bodies[-1])
    glued = set()
    for k, idx in enumerate(slots):
        if idx - 1 in glued:
            continue   # never two glued lines in a row
        t = lines[idx]['text']
        # The late slot prefers an ender; a line that does not end a sentence takes an opener.
        if k == 2 and t.endswith('.'):
            g = GLUE_END[seed % len(GLUE_END)]
            new = t[:-1] + ', ' + g
        else:
            g = GLUE_START[(seed + k) % len(GLUE_START)]
            new = g + ' ' + t
        add = _wc(new) - _wc(t)
        if _wc(new) > MAX_LINE_WORDS or total + add > MAX_TOTAL_WORDS:
            continue   # glue never breaks the breath or word cap; this slot stays plain
        lines[idx]['text'] = new
        total += add
        glued.add(idx)
    return lines
