"""The presenter: one file of behaviour, and the checks that keep its habits from turning into tics.

pk, 2026-12-11: "fix everhing spekaing character everthing we glm told". The behaviour lives in
skills/voice-director/presenter.md so a human reads it as one unit and a gate parses the same file; this
module is the gate. Habits are budgets a writer cannot exceed, never virtues it can maximise.

Three checks block, because each one is a real defect and a shipped reel cannot trip it by accident:
the frozen close, the address placement rule, and the reaction cap. Three stay advisory until pk says
otherwise: the rotation (the seed already decides it), the reaction-line emotion, and the glue budget.
"""
import re
import zlib
from pathlib import Path

import fact_composer
import frozen_lines_ne as fz
import talking_pass_ne as tp

PRESENTER_FILE = Path(__file__).resolve().parent.parent / 'skills' / 'voice-director' / 'presenter.md'
DEVANAGARI = re.compile('[\u0900-\u097F]')
REACTION_NE = tuple(fz.frozen_ne(p) for p in fact_composer.FIXED_LIBRARY)
REACTION_EMOTIONS = ('thoughtful', 'calm', 'curious')
ADDRESS = 'तपाईं'
REQUIRED = ('id', 'version', 'register', 'language', 'honorific', 'voice', 'opening', 'close', 'frozen_lines',
            'reaction_emotions', 'reaction_per_reel', 'glue_body_lines', 'glued_adjacent', 'address_lines')
GEMINI = Path(__file__).resolve().parent / 'gemini.py'


class PresenterError(ValueError):
    """The behaviour file itself is broken. Fail closed: a run that cannot read the presenter must not speak."""


def _value(raw):
    raw = raw.strip()
    if raw.startswith('[') and raw.endswith(']'):
        return [v.strip().strip('\'"') for v in raw[1:-1].split(',') if v.strip()]
    if re.fullmatch(r'-?\d+', raw):
        return int(raw)
    return raw.strip('\'"')


def parse(text):
    """Read the frontmatter block. Deliberately tiny: key: value and key: [a, b], so no parser dependency
    and no way for prose in the body to change what the gate reads."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != '---':
        raise PresenterError('presenter file has no frontmatter block')
    out, body_start = {}, None
    for i, line in enumerate(lines[1:], 1):
        if line.strip() == '---':
            body_start = i + 1
            break
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        if ':' not in line:
            raise PresenterError('presenter frontmatter line %d is not key: value' % (i + 1))
        key, raw = line.split(':', 1)
        out[key.strip()] = _value(raw)
    if body_start is None:
        raise PresenterError('presenter frontmatter block never closes')
    missing = [k for k in REQUIRED if k not in out]
    if missing:
        raise PresenterError('presenter file is missing %s' % ', '.join(missing))
    body = '\n'.join(lines[body_start:])
    if 'The four moves' not in body or 'Never' not in body:
        raise PresenterError('presenter body lost its moves or its never-list')
    return out, body


def load(path=PRESENTER_FILE):
    """The presenter's numbers, checked against the code they describe. Any drift fails closed."""
    meta, _body = parse(Path(path).read_text(encoding='utf-8'))
    if meta['register'] != 'presenter':
        raise PresenterError('presenter register is %r' % (meta['register'],))
    if meta['language'] != 'ne':
        raise PresenterError('the presenter speaks Nepali, the file says %r' % (meta['language'],))
    if meta['honorific'] != ADDRESS:
        raise PresenterError('the presenter honorific is %r, the file says %r' % (ADDRESS, meta['honorific']))
    if tp.HONORIFIC_OTHER.search(meta['honorific']):
        raise PresenterError('the presenter honorific %r is one the register gate refuses' % (meta['honorific'],))
    default_voice = re.search(r"TTS_VOICE = os\.environ\.get\('GEMINI_TTS_VOICE', '([^']+)'\)",
                              GEMINI.read_text(encoding='utf-8'))
    if not default_voice:
        raise PresenterError('cannot read the default TTS voice from scripts/gemini.py')
    if meta['voice'] != default_voice.group(1):
        raise PresenterError('the presenter voice is %r, the file says %r'
                             % (default_voice.group(1), meta['voice']))
    if meta['reaction_per_reel'] != 1:
        raise PresenterError('the reaction cap is 1 per reel, the file says %r' % (meta['reaction_per_reel'],))
    if list(meta['reaction_emotions']) != list(REACTION_EMOTIONS):
        raise PresenterError('reaction emotions must be %s' % ', '.join(REACTION_EMOTIONS))
    if meta['frozen_lines'] != 'rehook, signoff':
        raise PresenterError('the frozen lines are the re-hook and the sign-off, the file says %r'
                             % (meta['frozen_lines'],))
    return meta


def rotation(topic):
    """The reaction phrase the topic seed picks. fact_composer does the picking; this is the same sum, so a
    check can say which phrase this reel was entitled to."""
    return REACTION_NE[zlib.crc32(str(topic or '').encode()) % len(REACTION_NE)]


def problems(lines, topic='', path=PRESENTER_FILE):
    """(blocking, advisory) for one Nepali script. Blocking stops the run before a voice is spent."""
    meta = load(path)
    blocking, advisory = [], []
    rows = [(l.get('n'), fz.norm(l.get('text')), l) for l in (lines or [])]
    if not rows:
        return ['presenter: the script has no lines'], []
    nepali = any(DEVANAGARI.search(t) for _, t, _ in rows)

    reactions = [(n, t) for n, t, _ in rows if t in {fz.norm(v) for v in REACTION_NE}]
    if len(reactions) > meta['reaction_per_reel']:
        blocking.append('presenter: %d fixed reaction phrases on one reel (lines %s), the cap is %d'
                        % (len(reactions), ', '.join(str(n) for n, _ in reactions), meta['reaction_per_reel']))

    for n, t, line in rows:
        if ADDRESS in t and line.get('claims'):
            blocking.append('presenter: line %s addresses the viewer on a cited line; facts speak in the '
                            'third person' % n)

    if nepali:
        if rows[-1][1] != fz.norm(fz.SIGNOFF_NE):
            blocking.append('presenter: the close is not the frozen sign-off (%r)' % fz.SIGNOFF_NE)
        if not any(t == fz.norm(fz.FROZEN[fz.REHOOK_EN]) for _, t, _ in rows):
            advisory.append('presenter: no frozen re-hook; the quiet turn is how a viewer learns the shape')

    want = fz.norm(rotation(topic))
    if reactions and want not in {t for _, t in reactions}:
        advisory.append('presenter: topic %r rotates to %r, this reel used %r'
                        % (topic, want, reactions[0][1]))

    for n, t, line in rows:
        if t in {fz.norm(v) for v in REACTION_NE} and line.get('emotion') \
                and line['emotion'] not in REACTION_EMOTIONS:
            advisory.append('presenter: reaction on line %s is voiced %r, allowed %s'
                            % (n, line['emotion'], '/'.join(REACTION_EMOTIONS)))

    body = [(n, t) for n, t, _line in rows[1:-1]]
    glued = [n for n, t in body if tp.SPOKEN_GLUE_RE.match(t)]
    if len(glued) > meta['glue_body_lines']:
        advisory.append('presenter: %d glued body openers (lines %s), the budget is %d'
                        % (len(glued), ', '.join(str(n) for n in glued), meta['glue_body_lines']))
    elif meta['glued_adjacent'] == 0 and any(b - a == 1 for a, b in zip(glued, glued[1:])):
        advisory.append('presenter: two glued openers in a row (lines %s)' % ', '.join(str(n) for n in glued))
    return blocking, advisory
