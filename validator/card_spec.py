"""Card spec validator and builder. The model fills a small JSON spec; this module rejects anything not grounded in the claims
and turns it into the params assets/demo/cards.html reads. Deterministic, no model, no network.
Checks: template and icons from the allowed lists, size limits, one [[red]] word, English only, every number in the spec appears in the cited claims,
every row/stamp/number cites existing claim ids. It cannot judge whether the wording is good; a human still watches the reel."""
import re

# pk 2026-11-26: six card types, the brain picks one per card (skills/card-design).
TEMPLATES = {'beats', 'counter', 'compare_bars', 'gauge', 'table', 'checklist', 'envelope'}
# CARD-GROW-TEMPLATES: card_grow.py registers reviewed templates below (PR-reviewed only, never direct to main)
EXTRA_VALIDATORS = {}   # template -> fn(spec, E); filled by CARD-GROW-VALIDATORS blocks below
EXTRA_VISUALS = {}      # template -> fn(spec) -> dict; filled the same way
ICONS = {'heart', 'shield', 'warning', 'lightbulb', 'star', 'lightning', 'flame', 'snowflake', 'sun', 'drop', 'moon', 'check-circle', 'info',
         'screencast', 'paw-print', 'bone', 'magnifying-glass', 'bank', 'device-mobile', 'lock-key'}
NUMW = {'zero': 0, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10, 'eleven': 11, 'twelve': 12,
        'single': 1, 'both': 2, 'half': None, 'once': 1, 'twice': 2, 'first': 1, 'second': 2, 'third': 3, 'fourth': 4, 'fifth': 5}


def nums(text, loose_one=False):
    """set of numbers in text, digits or number words ('three' -> '3'), commas removed."""
    t = text.lower().replace(',', '')
    out = set(re.findall(r'\d+(?:\.\d+)?', t))
    for w, n in NUMW.items():
        if loose_one and w in ('one', 'single', 'once'):
            continue          # 'in one octopus' is a determiner, only digits count for the card text
        if n is not None and re.search(r'\b' + w + r'\b', t):
            out.add(str(n))
    return out


def plain(t):
    return re.sub(r'\[\[|\]\]', '', t or '')


def validate_spec(spec, claims, icons=ICONS):
    """claims: [{'id','text'}]. Returns (errors, warnings)."""
    E, W = [], []
    if not isinstance(spec, dict):
        return ['card spec is missing or not an object'], W
    ctext = {c['id']: c['text'] for c in claims}
    if spec.get('template', 'beats') not in TEMPLATES:
        E.append('card template %r not allowed' % spec.get('template'))
    title = spec.get('title', '')
    if not (2 <= len(plain(title).split()) <= 6):
        E.append('card title must be 2 to 6 words')
    if len(re.findall(r'\[\[[^\]]+\]\]', title)) != 1:
        E.append('card title needs exactly one [[red]] keyword')
    texts = [('title', plain(title), [])]
    if spec.get('tag_icon') not in icons:
        E.append('tag_icon %r is not in the Phosphor list' % spec.get('tag_icon'))
    t = spec.get('template', 'beats')
    has_n = spec.get('number') not in (None, '')
    if t in ('beats', 'counter'):
        if has_n:
            if not str(spec['number']).isdigit() or len(str(spec['number'])) > 3:
                E.append('number must be a whole number up to 3 digits')
            texts.append(('number', str(spec['number']), spec.get('number_claims', [])))
            texts.append(('number_label', spec.get('number_label', ''), spec.get('number_claims', [])))
            texts.append(('number_sub', spec.get('number_sub', ''), spec.get('number_claims', [])))
            if not spec.get('number_claims'):
                E.append('number needs number_claims')
        elif t == 'counter':
            E.append('counter needs a number')
        if has_n and len(plain(title)) > 22:
            E.append('with a number the title must fit one line (22 characters or fewer)')
        rows = spec.get('rows', []) or []
        if t == 'counter' and rows:
            E.append('counter shows no rows')
        if len(rows) > (2 if has_n else 3):
            E.append('too many rows: %d (max %d)' % (len(rows), 2 if has_n else 3))
        for i, r in enumerate(rows):
            if r.get('icon') not in icons:
                E.append('row %d icon %r is not in the Phosphor list' % (i + 1, r.get('icon')))
            if r.get('badge') and r.get('badge_icon') not in icons:
                E.append('row %d badge_icon %r is not in the Phosphor list' % (i + 1, r.get('badge_icon')))
            if not r.get('claims'):
                E.append('row %d needs claims' % (i + 1))
            if len(r.get('left', '') + r.get('right', '') + r.get('badge', '')) > 34:
                E.append('row %d text is longer than 34 characters (must fit one line)' % (i + 1))
            texts.append(('row %d' % (i + 1), ' '.join([r.get('left', ''), r.get('right', ''), r.get('badge', '')]), r.get('claims', [])))
        st = spec.get('stamp')
        if st:
            if len(st.split()) > 3 or len(st) > 18:
                E.append('stamp must be 1 to 3 words and at most 18 characters')
            if not spec.get('stamp_claims'):
                E.append('stamp needs stamp_claims')
            texts.append(('stamp', st, spec.get('stamp_claims', [])))
        else:
            W.append('no stamp')
    elif t == 'compare_bars':
        unit = spec.get('unit', '')
        if not unit or len(unit) > 12:
            E.append('compare_bars needs one short shared unit (max 12 characters)')
        for side in ('a', 'b'):
            s = spec.get(side) or {}
            cl = s.get('claims', [])
            if not cl:
                E.append('bar %s needs claims' % side)
            if not (1 <= len(s.get('label', '')) <= 20):
                E.append('bar %s label must be 1 to 20 characters' % side)
            if not str(s.get('value', '')).isdigit():
                E.append('bar %s value must be a whole number' % side)
            texts.append(('bar %s' % side, str(s.get('value', '')) + ' ' + s.get('label', ''), cl))
        if (spec.get('a') or {}).get('value') == (spec.get('b') or {}).get('value'):
            E.append('compare_bars needs two different values')
    elif t == 'gauge':
        cl = spec.get('claims', [])
        if not cl:
            E.append('gauge needs claims')
        for f in ('numerator', 'denominator'):
            if not str(spec.get(f, '')).isdigit():
                E.append('gauge %s must be a whole number from the claims' % f)
        num, den = str(spec.get('numerator', '')), str(spec.get('denominator', ''))
        if num.isdigit() and den.isdigit() and not (0 < int(den) and 0 <= int(num) <= int(den)):
            E.append('gauge needs 0 <= numerator <= denominator')
        texts.append(('gauge value', num + ' ' + den, cl))
        for f in ('label', 'low_label', 'high_label'):
            if not (1 <= len(spec.get(f, '')) <= 24):
                E.append('gauge %s must be 1 to 24 characters' % f)
            texts.append(('gauge ' + f, spec.get(f, ''), cl))
    elif t == 'table':
        cols = spec.get('columns', []) or []
        rows = spec.get('rows', []) or []
        if not (2 <= len(cols) <= 3):
            E.append('table needs 2 or 3 columns')
        if not (1 <= len(rows) <= 3):
            E.append('table needs 1 to 3 rows')
        for c in cols:
            if not (1 <= len(c) <= 12):
                E.append('table column header %r must be 1 to 12 characters' % c)
        for i, r in enumerate(rows):
            cells = r.get('cells', []) if isinstance(r, dict) else []
            cl = r.get('claims', []) if isinstance(r, dict) else []
            if len(cells) != len(cols):
                E.append('table row %d must have %d cells' % (i + 1, len(cols)))
            if not cl:
                E.append('table row %d needs claims' % (i + 1))
            for cell in cells:
                if len(cell) > 16:
                    E.append('table row %d cell %r is longer than 16 characters' % (i + 1, cell))
            texts.append(('table row %d' % (i + 1), ' '.join(cells), cl))
    elif t == 'checklist':
        items = spec.get('items', []) or []
        if not (2 <= len(items) <= 4):
            E.append('checklist needs 2 to 4 items')
        for i, it in enumerate(items):
            if it.get('icon') not in icons:
                E.append('checklist item %d icon %r is not in the Phosphor list' % (i + 1, it.get('icon')))
            if not it.get('claims'):
                E.append('checklist item %d needs claims' % (i + 1))
            if not (1 <= len(it.get('text', '')) <= 30):
                E.append('checklist item %d text must be 1 to 30 characters' % (i + 1))
            texts.append(('checklist item %d' % (i + 1), it.get('text', ''), it.get('claims', [])))
    elif t == 'envelope':
        st = spec.get('stamp', '')
        if not st or len(st.split()) > 3 or len(st) > 18:
            E.append('envelope needs a stamp of 1 to 3 words and at most 18 characters')
        if not spec.get('stamp_claims'):
            E.append('envelope stamp needs stamp_claims')
        texts.append(('stamp', st, spec.get('stamp_claims', [])))
        if not (1 <= len(spec.get('label', '')) <= 30):
            E.append('envelope label must be 1 to 30 characters')
        texts.append(('envelope label', spec.get('label', ''), spec.get('stamp_claims', [])))
        chars = spec.get('characters', []) or []
        if len(chars) != 2 or any(c not in icons for c in chars):
            E.append('envelope needs exactly two character icons from the Phosphor list')
    for name, t, cl in texts:
        if re.search(r'[\u0900-\u097F]', t) or re.search(r'[\U0001F300-\U0001FAFF\u2600-\u27BF]', t):
            E.append('%s has Devanagari or emoji' % name)
        if re.search(r'[<>{}]', t):
            E.append('%s has markup characters' % name)
        bad = [c for c in cl if c not in ctext]
        if bad:
            E.append('%s cites unknown claim ids %s' % (name, bad))
        allowed = set().union(*[nums(ctext[c]) for c in (cl or ctext) if c in ctext])   # the title may use any claim
        allowed = allowed | {str(int(a) - int(b)) for a in allowed for b in allowed if a.isdigit() and b.isdigit() and int(a) > int(b)}   # '3 hearts, 2 to the gills' allows '1 to the body'
        extra = nums(t, loose_one=True) - allowed
        if extra:
            E.append('%s has number(s) %s not in the cited claims' % (name, sorted(extra)))
    grow_ctx = {'claims': [{'id': c['id'], 'text': c['text']} for c in claims], 'nums': nums, 'plain': plain, 'icons': icons}
    for fn in EXTRA_VALIDATORS.get(spec.get('template', 'beats'), ()):   # CARD-GROW-HOOK: reviewed grow templates add checks here (t is rebound by the texts loop)
        fn(spec, E, grow_ctx)
    return E, W


def unknown_template_error(errors):
    """Return the requested template name when the ONLY card errors are the unknown-template one, else None.
    Autogrow (pk 2026-11-26 'Autogrow'): a gap the library lacks is recorded and grown separately, the reel falls back."""
    names = []
    for e in errors:
        m = re.fullmatch(r"card template '([^']+)' not allowed", e)
        if not m:
            return None
        names.append(m.group(1))
    return names[0] if names else None


def build_visual(spec):
    """params for cards.html (only the fields it reads)"""
    t = spec.get('template', 'beats')
    v = {k: spec[k] for k in ('template', 'title', 'tag_icon', 'kicker') if spec.get(k) not in (None, '')}
    v.setdefault('template', 'beats'); v.setdefault('kicker', 'Science fact')
    if t in ('beats', 'counter'):
        for k in ('number', 'number_label', 'number_sub', 'stamp'):
            if spec.get(k) not in (None, ''):
                v[k] = spec[k]
        v['rows'] = [{k: r.get(k, '') for k in ('icon', 'left', 'right', 'badge', 'badge_icon')} for r in spec.get('rows', [])]
    elif t == 'compare_bars':
        v['a'] = {k: (spec.get('a') or {}).get(k, '') for k in ('label', 'value')}
        v['b'] = {k: (spec.get('b') or {}).get(k, '') for k in ('label', 'value')}
        v['unit'] = spec.get('unit', '')
        if spec.get('footer'):
            v['footer'] = spec['footer']
    elif t == 'gauge':
        for k in ('numerator', 'denominator', 'label', 'low_label', 'high_label'):
            v[k] = spec.get(k, '')
    elif t == 'table':
        v['columns'] = list(spec.get('columns', []))
        v['rows'] = [list(r.get('cells', [])) for r in spec.get('rows', [])]
    elif t == 'checklist':
        v['items'] = [{k: it.get(k, '') for k in ('icon', 'text')} for it in spec.get('items', [])]
    elif t == 'envelope':
        v['stamp'] = spec.get('stamp', '')
        v['label'] = spec.get('label', '')
        v['characters'] = list(spec.get('characters', []))
    if t in EXTRA_VISUALS:
        v.update(EXTRA_VISUALS[t](spec))
    return v


# CARD-GROW-VALIDATORS: card_grow.py inserts reviewed template validators and visual extractors below this line
