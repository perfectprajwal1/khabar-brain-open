"""Hook-style picker support (pk 2026-12-04 'make a skill and add this': his Hook book doc).

The writer picks one of 5 styles (curiosity, bold, story, value, question) and writes an
ORIGINAL hook in it. The 50 doc lines are style anchors, never templates to fill: a hook
that matches one after bracket-stripping is a clone and the writer's check chain rejects it
(no gate loosened - this is a new, stricter check pk asked for)."""
import json, re
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / 'assets' / 'hooks' / 'hook_styles.json'


def _templates():
    d = json.loads(DATA.read_text())
    out = []
    for style in d['styles']:
        out += style['anchors']
    return out


def _norm(s):
    s = re.sub(r'\[[^\]]*\]', ' ', s.lower())  # strip the doc's [brackets]
    return re.sub(r'\W+', ' ', s).strip()


def clone_of_template(line):
    """True when the spoken hook copies a Hook-book anchor (>=0.75 token overlap after
    normalization): an original hook in a style shares its angle, not its words."""
    from difflib import SequenceMatcher
    n = _norm(line or '')
    if len(n) < 8:
        return None
    for t in _templates():
        tn = _norm(t)
        if not tn:
            continue
        if n in tn or tn in n:
            return t
        if SequenceMatcher(None, n, tn).ratio() >= 0.75:
            return t
    return None
