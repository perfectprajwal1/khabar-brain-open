"""Deterministic length repair: one extra evidence-backed line when the writer lands short (main 2026-12-12).

The writer produced 72 words against a 75 floor on four consecutive runs, while reporting word_count 82 and 86
in its own reply. Its self-count is fabricated, so a prompt that asks it to count cannot fix this. What can fix
it is arithmetic: count in code, ask for exactly ONE more line that expands a named claim with words its quote
contains, judge that line with the same checks the writer faces, append it, recount, and stop after two tries.

Nothing here moves a band or a gate. The band still refuses a short script; this only gives the writer a way to
reach it without regenerating the whole script, so nothing else in the script can shift when it fires.
"""
from __future__ import annotations

import json
import re

MAX_ADDED_LINES = 2


def word_count(lines) -> int:
    return sum(len((l.get('text') or '').split()) for l in lines or [])


def is_short_band_error(errors) -> bool:
    """True when the only thing wrong is that the draft is under the word floor."""
    errs = [str(e) for e in errors or []]
    return bool(errs) and all('words before voice' in e for e in errs)


def _claim_quotes(claim) -> list[str]:
    out = []
    for s in claim.get('sources') or []:
        for q in (s.get('quotes') or ([s['quote']] if s.get('quote') else [])):
            if q:
                out.append(q)
    return out


def pick_claim(research, spoken_text: str) -> dict | None:
    """The claim with the most quoted words the script has not spoken yet: the richest thing left to say."""
    best, best_score = None, 0
    spoken = set(re.findall(r"[a-z0-9']+", (spoken_text or '').lower()))
    for c in research.get('claims') or []:
        words = set()
        for q in _claim_quotes(c):
            words |= set(re.findall(r"[a-z0-9']+", q.lower()))
        score = len(words - spoken)
        if score > best_score:
            best, best_score = c, score
    return best


def build_prompt(claim: dict, script: dict, short_by: int) -> str:
    quotes = _claim_quotes(claim)
    return (
        "You are adding ONE line to a spoken script that is %d words under its minimum.\n"
        "Write exactly one new spoken line that explains claim %s, using only words its quotes contain.\n"
        "CLAIM %s: %s\n"
        "ITS QUOTES:\n%s\n"
        "Rules: 8 to 14 words. No number, year, scope word (only, most, first, never, every, largest) or name "
        "that the quotes do not state. Do not repeat a sentence already in the script. Plain conversational "
        "English, one breath.\n"
        "SCRIPT SO FAR:\n%s\n"
        'Reply ONLY JSON: {"text":"...","claims":["%s"],"emotion":"curious","role":"body"}'
        % (short_by, claim.get('id'), claim.get('id'), claim.get('text', ''),
           '\n'.join('- ' + q for q in quotes),
           '\n'.join('%d. %s' % (i + 1, l.get('text', '')) for i, l in enumerate(script.get('lines') or [])),
           claim.get('id'))
    )


def insert_line(script: dict, line: dict) -> dict:
    """Insert the new line before the closing takeaway, keeping n sequential and every other line untouched."""
    lines = list(script.get('lines') or [])
    at = len(lines) - 1 if lines and (lines[-1].get('role') == 'takeaway') else len(lines)
    lines.insert(at, line)
    for i, l in enumerate(lines):
        l['n'] = i + 1
    out = dict(script)
    out['lines'] = lines
    return out


def add_lines(script: dict, research: dict, llm_run, line_errors, band_floor: int, save=None):
    """(script, added, notes). Adds at most MAX_ADDED_LINES lines, each judged by line_errors before it is kept.

    line_errors(line) must return [] for a line the gates would accept; it is the caller's own writer check
    applied to the single new line, so nothing is loosened for repair.
    """
    notes, added = [], 0
    for _ in range(MAX_ADDED_LINES):
        count = word_count(script.get('lines'))
        if count >= band_floor:
            break
        claim = pick_claim(research, ' '.join(l.get('text', '') for l in script.get('lines') or []))
        if not claim:
            notes.append('no claim left with unspoken quoted words')
            break
        prompt = build_prompt(claim, script, band_floor - count)
        try:
            reply = llm_run(prompt)
        except Exception as e:                     # a failed request is a failed repair, never a crash
            notes.append('request failed: %s: %s' % (type(e).__name__, str(e)[:120]))
            break
        if isinstance(reply, tuple) and reply:      # llm.run returns (reply, meta)
            reply = reply[0]
        text = ''
        if isinstance(reply, dict):
            text = reply.get('text') or ''
            if not text and reply.get('lines'):
                # the model often answers with a whole script shape; take the one new line it offers
                first = reply['lines'][0] if isinstance(reply['lines'], list) and reply['lines'] else {}
                text = (first or {}).get('text', '') if isinstance(first, dict) else str(first)
            if not text and reply.get('line'):
                text = str(reply.get('line'))
        line = {'n': 0, 'text': str(text).strip(), 'claims': [claim.get('id')], 'emotion': 'curious', 'role': 'body'}
        if not line['text']:
            notes.append('empty line returned; reply was %r' % (json.dumps(reply)[:300] if isinstance(reply, (dict, list)) else reply,))
            break
        errs = [str(e) for e in (line_errors(line) or [])]
        if errs:
            notes.append('line refused: ' + '; '.join(errs[:3]))
            break
        script = insert_line(script, line)
        added += 1
        notes.append('added line for %s (%d words)' % (claim.get('id'), word_count(script['lines'])))
        if save:
            save(script)
    return script, added, notes
