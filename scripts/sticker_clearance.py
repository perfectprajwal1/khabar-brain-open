"""Measure where a bare card's type actually ends, from a rendered frame, and decide whether a sticker fits.

main 2026-12-10 frame review: a tile whose top edge sits against the last line reads as a collision, so a
character count is not good enough. The panel draws the type and the tile at fixed geometry, so a probe
render of the card without any sticker gives the real type box; the tile then needs STICKER_MIN_GAP of
empty pixels below it or the card gets no sticker at all.
"""
CARD_H = 960
STICKER_SIZE = 196
STICKER_BOTTOM = 22
STICKER_TOP = CARD_H - STICKER_BOTTOM - STICKER_SIZE   # 742
MIN_GAP = 28            # empty pixels required between the last line of type and the tile
HEADER_H = 250          # brand band and kicker sit above the type block
TYPE_MIN_LUM = 150


def type_bottom(png_path):
    """Lowest row of type on a card, in pixels from the top. None when the card is empty."""
    try:
        from PIL import Image
        import numpy as np
    except Exception as e:
        raise SystemExit('Sticker clearance needs Pillow and numpy: %s' % e)
    im = np.array(Image.open(png_path).convert('L'))
    mask = im > TYPE_MIN_LUM
    mask[:HEADER_H, :] = False
    rows = np.where(mask.any(axis=1))[0]
    return int(rows.max()) if len(rows) else None


def gap(png_path):
    b = type_bottom(png_path)
    return None if b is None else STICKER_TOP - b


def fits(png_path):
    g = gap(png_path)
    return g is not None and g >= MIN_GAP
