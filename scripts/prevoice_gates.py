"""Every gate that can run without audio, run BEFORE the voice is spent.

main, 2026-12-11: two builds in a row spent the Gemini voice (10 requests each)
and only then died - 48687955037 on the opening typography fit, 48691787662 on
the content-drift gate, which the script-only path never reached because the
no-voice exit skipped it. A script-only run now runs the same gates a full build
runs up to the voice:

- content_drift: every content word of every line against its cited quotes, and
  the pack topic against the script (read from script-en.json, the English lines,
  because the quotes and the topic are English);
- the opening/key/final typography fit that engine/auto_typography.py applies,
  for the parts of it that are pure text: the token and character budget, words
  too long to fit an 18-character line, the line count, and the exact-spoken-
  phrase rule. The parts that need the voice (matching the title to one aligned
  word onset, and the spill past the scene cut) cannot run here and are named in
  the report instead of being guessed at.
"""
import json
import re
import sys
from pathlib import Path

import content_drift
import presenter

_ENGINE = Path(__file__).resolve().parents[1] / 'engine'
if str(_ENGINE) not in sys.path:
    sys.path.insert(0, str(_ENGINE))

HOOK_MAX_TOKENS, HOOK_MAX_CHARS, HOOK_MAX_LINES = 24, 140, 7
OTHER_MAX_TOKENS, OTHER_MAX_CHARS, OTHER_MAX_LINES = 8, 62, 3
LINE_WIDTH = 18


def _tokens(text):
    from auto_typography import tokens
    return tokens(text)


def _wrap_lines(title):
    lines, line = [], ''
    for word in title.split():
        if len(word) > LINE_WIDTH:
            return None
        if len((line + ' ' + word).strip()) > LINE_WIDTH:
            lines.append(line)
            line = word
        else:
            line = (line + ' ' + word).strip()
    if line:
        lines.append(line)
    return lines


def typography_problems(lines):
    """The text-only half of engine/auto_typography.apply_auto_text, on the same candidates it picks.

    Returns (blocking, advisory). Only the opening card blocks: new_story_top_prepare.py raises when the
    hook line gets no typography, while a key or final line that misses its budget falls back to a plain
    card and the reel still renders (that is the renderer's own behaviour, mirrored here, not widened)."""
    problems, advisory = [], []
    if not lines:
        return ['no script lines']
    candidates = [(0, 'hook')]
    if len(lines) > 2:
        candidates.append((1, 'key'))
    if len(lines) > 1:
        candidates.append((len(lines) - 1, 'final'))
    seen = set()
    for index, role in candidates:
        if index in seen:
            continue
        seen.add(index)
        line = lines[index]
        title = (line.get('text') or '').strip()
        wanted, heard = _tokens(title), _tokens(line.get('text') or '')
        max_tokens, max_chars, max_lines = ((HOOK_MAX_TOKENS, HOOK_MAX_CHARS, HOOK_MAX_LINES) if role == 'hook'
                                           else (OTHER_MAX_TOKENS, OTHER_MAX_CHARS, OTHER_MAX_LINES))
        if not wanted:
            (problems if role == 'hook' else advisory).append(
                'line %s (%s): no readable words for the kinetic text' % (line.get('n'), role))
            continue
        if len(wanted) > max_tokens or len(title) > max_chars:
            (problems if role == 'hook' else advisory).append(
                'line %s (%s): %d tokens / %d chars exceeds the %d/%d kinetic budget'
                % (line.get('n'), role, len(wanted), len(title), max_tokens, max_chars))
            continue
        if not any(heard[i:i + len(wanted)] == wanted for i in range(len(heard) - len(wanted) + 1)):
            (problems if role == 'hook' else advisory).append(
                'line %s (%s): title is not an exact spoken phrase' % (line.get('n'), role))
            continue
        wrapped = _wrap_lines(title)
        if wrapped is None:
            (problems if role == 'hook' else advisory).append(
                'line %s (%s): a word is longer than the %d-character line' % (line.get('n'), role, LINE_WIDTH))
        elif len(wrapped) > max_lines:
            (problems if role == 'hook' else advisory).append(
                'line %s (%s): %d lines at %d characters exceeds the %d-line limit'
                % (line.get('n'), role, len(wrapped), LINE_WIDTH, max_lines))
    return problems, advisory


def register_hits(lines):
    """The Nepali register list from talking_pass_ne, as a warning (main 2026-12-11, GLM R3).

    main's rollout decision: record every hit in the artifact for the next few reels and do not block on
    it yet - it would refuse scripts that ship today, and the point is to see what it says about real
    output before it starts stopping builds. keep_digits=True because nepali_pass requires digit identity,
    and retry_hits is deliberately not used here: its 70-75 word band and hook budget contradict
    validate_draft's 65-85 band and the typography budget.
    """
    if not any(re.search('[\u0900-\u097F]', (l.get('text') or '')) for l in lines):
        return []
    try:
        import talking_pass_ne
    except Exception as exc:
        return ['register check could not run: %r' % (exc,)]
    hits = []
    for line in lines:
        text = (line.get('text') or '').strip()
        try:
            found = talking_pass_ne.blocking_hits(text, keep_digits=True)
        except Exception as exc:
            return ['register check could not run: %r' % (exc,)]
        for h in found:
            hits.append('line %s: %s' % (line.get('n'), h))
    return hits


def _topic(attempt):
    """The topic seed the reaction phrase rotates on. Tolerant: a missing topic only costs a rotation note."""
    for name in ('selection.json', 'script-en.json', 'research.json'):
        path = attempt / name
        try:
            data = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            topic = data.get('topic') or (data.get('research') or {}).get('topic') if isinstance(
                data.get('research'), dict) else data.get('topic')
            if topic:
                return topic
    return ''


def run(attempt_dir, fact=None):
    """All pre-voice problems for one attempt. Empty blocking list means the gates are clean.

    Returns (blocking, advisory); advisory entries are recorded but do not stop the reel."""
    attempt = Path(attempt_dir)
    problems = []
    drift = content_drift.run(attempt)
    if drift and (fact or {}).get('category') == 'space':
        (attempt / 'drift-warning.json').write_text(json.dumps(
            {'ok': False, 'blocking': False,
             'note': 'Space niche: content-drift check is a warning, not a block (pk 2026-11-27).',
             'problems': drift}, indent=2))
        drift = []
    problems += ['content-drift: ' + p for p in drift]
    # The renderer reads script_humanized.json, so the fit check reads the same file: the words that will be
    # printed are the words the voice says, not the English ones the drift gate compares against.
    lines = json.loads((attempt / 'script_humanized.json').read_text()).get('lines', [])
    blocking, advisory = typography_problems(lines)
    problems += ['typography: ' + p for p in blocking]
    # main 2026-12-12, after the content audit: the register list was recorded and the reel shipped anyway, so a
    # Nepali script could go out with an indirect question, a one-word fragment or a truncated loanword. These block
    # now, and so do the frozen-line checks. Fail closed; the reason goes back to the writer, which is where a fix
    # belongs.
    problems += ['register: ' + h for h in register_hits(lines)]
    try:
        import nepali_ship
        problems += ['nepali: ' + p for p in nepali_ship.problems(lines)]
    except Exception as exc:
        problems += ['nepali: the ship check could not run: %r' % (exc,)]
    # The presenter's own habits (scripts/presenter.py reads skills/voice-director/presenter.md). Three of its
    # checks block - the reaction cap, the address placement rule and the frozen close - because each one is a
    # real defect; the rotation, the reaction emotion and the glue budget stay advisory until pk says otherwise.
    try:
        presenter_block, presenter_advisory = presenter.problems(lines, topic=_topic(attempt))
    except presenter.PresenterError as exc:
        presenter_block, presenter_advisory = ['presenter: %s' % exc], []
    problems += presenter_block
    advisory += presenter_advisory
    return problems, ['typography: ' + p for p in advisory]


if __name__ == '__main__':
    blocking, advisory = run(sys.argv[1])
    print(json.dumps({'ok': not blocking, 'problems': blocking, 'advisory': advisory}, indent=2, ensure_ascii=False))
    raise SystemExit(1 if blocking else 0)
