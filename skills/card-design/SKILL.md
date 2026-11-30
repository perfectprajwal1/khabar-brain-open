# Card design: pick and fill the scene card for each story (pk 2026-11-26)

The brain designs the card for every new story itself. The brand NEVER changes; only the card type and its content change per story.

## Brand (fixed, never re-decide)
- Background: maroon-to-black radial gradient (#4a0d12 to #0b0606), paper text #F3EDE3, red #D7141E / hot #F0303A / deep #9E0C14, icon gold #FFDC00.
- Mukta ExtraBold titles, one [[red]] keyword per title, KM logo chip top-left, thin red progress bar.
- One idea per screen; elements accumulate; nothing flashes or loops forever.

## Pick the card type from the fact shape (exactly one per card)
- `beats` (default, any fact): title + tag icon + optional big number + rows + stamp.
- `counter`: the story IS one surprising number ("8 minutes", "3 hearts"). Big count-up number, label, sub-line.
- `compare_bars`: two things measured on the same scale ("A outweighs B"). Two bars, same unit, both values in the claims.
- `gauge`: a position between two poles ("hard to easy", "cold to hot"). numerator/denominator both from the claims; the fraction is computed, never invented.
- `table`: 2-3 columns and up to 3 rows of parallel facts (name vs property). Every row cites claims.
- `checklist`: 2-4 short parallel points ("what makes it survive"). Each item cites claims.
- `envelope`: a stamp-card for secrets/warnings/ratings ("TOP SECRET", "DO NOT EAT"). Stamp 1-3 words + label + two character icons.
If none fits, use `beats` with title, one row, stamp.

## Autogrow (pk 2026-11-26 "Autogrow")
When a story clearly wants a card type the library does not have (a timeline, a map, a scale ladder...), you MAY set `template` to ONE new snake_case name that describes the card you want, and fill the rest of the spec as usual (title, tag_icon, the fields the card would need, claim ids). The pipeline records it as a grow request, this reel still ships with `beats`, and the new type is searched, license-checked, rendered and reviewed separately before it ever joins the library. Do this at most once per story, only when none of the existing types is honestly close; never invent a name to dodge the grounding rules.

## Typography and motion (adopted from MIT kinetic-typography skill, vendored)
- Static type first: display line-height 1.1-1.2, tightened tracking; motion never rescues bad type.
- Reveal by WORD for titles (energetic, 40-70 ms apart), never by character on long lines. Mask/rise reveal preferred over fades.
- Ease-out entrances; cap the full reveal near 800 ms; then hold.
- Where this file and skills/motion-rules disagree, motion-rules wins (its timings are tuned to this pipeline).

## Grounding (hard rules, enforced by validator/card_spec.py)
- Every number, row, stamp, gauge value and table cell cites claim ids and uses only words and numbers from those claims. A number not in the claims rejects the card.
- Stamp 1-3 words, max 18 characters. No emoji, no Devanagari, no markup characters on cards.
- Icons only from the allowed Phosphor list in card_spec.py.
- Never relax a rule to make a design fit: if the facts cannot fill a card type, pick a simpler one.

## Non-goals
No new fonts, colours, sounds, providers or publishing. The model fills the spec only; timings and layout are code.
