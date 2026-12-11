"""Can this material fill the script without padding?

main 2026-12-11, from a measured failure: the writer was answering fully and short. One refused draft was 8 lines
and 64 words, and three of its six body lines carried no claim at all ("That sounds quite strange, right?"). The
model was meeting the shape and filling the gap with filler, which the pre-voice gate then refuses by name. So the
topic never had enough propositions for the body, and the writer was being asked to invent length.

This is the upstream test: count the distinct factual propositions the ledger actually carries, and require enough
of them to fill the body at the prompt's own line floor. A topic that cannot support that is skipped before the
writer is called, so a thin topic costs one cheap check instead of a full write, and attempts-to-admit becomes a
measure of topic supply rather than of writer behaviour.

No filler allowance, and nothing here accepts padding to reach a count.
"""
from __future__ import annotations

import word_band as wb

# Two of the lines are the hook and the takeaway, which carry no claim.
NON_FACTUAL_LINES = 2


def claims(ledger) -> list[dict]:
    """The claim list from either a bare ledger or the {ledger: {...}} record the build writes."""
    if not isinstance(ledger, dict):
        return []
    inner = ledger.get('ledger', ledger)
    if not isinstance(inner, dict):
        return []
    return [c for c in (inner.get('claims') or []) if isinstance(c, dict) and (c.get('text') or '').strip()]


def distinct_propositions(ledger) -> int:
    """How many different propositions the material states. Two claims saying the same thing are one."""
    seen: list[set[str]] = []
    for c in claims(ledger):
        toks = set(' '.join(c['text'].lower().split()).split())
        if not toks:
            continue
        if any(len(toks & s) / max(1, len(toks | s)) > 0.8 for s in seen):
            continue
        seen.append(toks)
    return len(seen)


def body_lines(lang: str = "en") -> int:
    """The body lines the prompt asks for: the line floor minus the hook and the takeaway."""
    return max(1, wb.line_floor(lang) - NON_FACTUAL_LINES)


def can_support(ledger, lang: str = "en") -> tuple[bool, str]:
    """(True, ok) when the material can fill the body with claims; otherwise (False, the refusing test)."""
    need = body_lines(lang)
    have = distinct_propositions(ledger)
    if have >= need:
        return True, "ok: %d distinct propositions for %d body lines" % (have, need)
    return False, ("S1 thin material: %d distinct propositions, the body needs %d, so the writer would have to "
                   "pad; topic skipped before the writer" % (have, need))
