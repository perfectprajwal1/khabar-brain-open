"""Optional sticker art on the top panel's cards (pk 2026-12-10 via main: "sometimes arts emoji sticker animations").

Only some cards carry one: the hook, and at most two fact cards whose line is about money or about how much power is
used. The glyphs are Tabler (MIT) and live in dev/thunder-top/stickerArt.ts; the ids here must exist there, so a
sticker never renders as nothing.
"""
import re

# every id here must have a glyph in dev/thunder-top/stickerArt.ts
AVAILABLE = ('rupee-np', 'bolt', 'bulb', 'currency-rupee', 'gauge', 'receipt')

MONEY = re.compile(r'मूल्य|महसुल|दर|बिल|रुपैयाँ|रु|खर्च|प्रतिशत|तिर्न|शुल्क')
USAGE = re.compile(r'प्रयोग|खपत|युनिट|मिटर|बढ|घट|तह')


def pick(text, role=''):
    """The sticker id for one line, or None."""
    t = text or ''
    if role == 'hook':
        return 'bolt'
    if MONEY.search(t):
        return 'rupee-np'
    if USAGE.search(t):
        return 'gauge'
    return None


# The bare card caps its type at 96px (headline-fit.ts ROOMY_MAX_SIZE), which wraps to about five lines at
# 130 characters and leaves the sticker's 196px clear at the bottom. Past that the type reaches the sticker.
MAX_TITLE = 130


def attach(scenes, limit_facts=2):
    """Set scene['art'] on the hook and at most `limit_facts` fact scenes. Never on the closing card.

    scenes: the timeline scene dicts, in order, each with 'title'/'narration' and 'kinetic_role'.
    Returns the number of stickers placed.
    """
    if not scenes:
        return 0
    placed = 0
    facts = 0
    for i, s in enumerate(scenes):
        if i == len(scenes) - 1:
            continue                      # the closing card stays clean
        text = s.get('narration') or s.get('title') or ''
        if len((s.get('title') or text).strip()) > MAX_TITLE:
            continue                      # never over the words: a long card leaves no empty space
        role = s.get('kinetic_role') or ('hook' if i == 0 else '')
        icon = pick(text, role)
        if not icon or icon not in AVAILABLE:
            continue
        if i == 0:
            s['art'] = {'icon': icon}
            placed += 1
            continue
        if facts >= limit_facts:
            continue
        s['art'] = {'icon': icon}
        placed += 1
        facts += 1
    return placed
