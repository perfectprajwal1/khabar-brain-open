"""Cut each card's spoken line into short phrases, one card per phrase.

pk 2026-12-11 via main: "less words instead we shows animaiton footage other things". A card holding a whole
sentence has to set its type small, and the panel ends up mostly empty; a card holding a short phrase can set its
type large and leave the rest of the panel to the visual.

Nothing is re-recorded and nothing is re-worded. The voice, the words and the total duration stay exactly as they
are: the same spoken words are re-cut into more, shorter cards, each starting on the word it speaks. Words are
never dropped, added or reordered - the split is asserted to preserve the word sequence end to end.

Split points, in order of preference: a danda or sentence end, then a comma, then a word boundary. A phrase aims
for at most MAX_WORDS words, and a trailing fragment shorter than MIN_WORDS is merged back into its neighbour so a
card never carries one word alone.
"""
from __future__ import annotations

import json
import re

MAX_WORDS = 7
MIN_WORDS = 2
SPLIT_CHARS = ("।", "?", "!", ".")
SOFT_CHARS = (",", ";", ":")


def _clean(word: str) -> str:
    return re.sub(r"^[^\w\u0900-\u097F]+|[^\w\u0900-\u097F]+$", "", word)


def _is_hard(word: str) -> bool:
    return word.strip().endswith(SPLIT_CHARS)


def _is_soft(word: str) -> bool:
    return word.strip().endswith(SOFT_CHARS)


def split_words(words: list[str]) -> list[list[str]]:
    """Group a line's words into phrases. Pure function, no timing involved.

    Pass 1 breaks at sentence ends, pass 2 breaks an over-long clause at a comma and only then at a word
    boundary, pass 3 folds a fragment shorter than MIN_WORDS back into its neighbour. Nothing is reordered.
    """
    if not words:
        return []
    # pass 1: sentence ends
    clauses: list[list[str]] = []
    cur: list[str] = []
    for w in words:
        cur.append(w)
        if _is_hard(w):
            clauses.append(cur)
            cur = []
    if cur:
        clauses.append(cur)
    # pass 2: an over-long clause splits at commas first, then at a word boundary
    phrases: list[list[str]] = []
    for clause in clauses:
        if len(clause) <= MAX_WORDS:
            phrases.append(clause)
            continue
        chunk: list[str] = []
        for w in clause:
            chunk.append(w)
            if (len(chunk) >= 3 and _is_soft(w)) or len(chunk) >= MAX_WORDS:
                phrases.append(chunk)
                chunk = []
        if chunk:
            phrases.append(chunk)
    # pass 3: no one-word card; fold a short fragment into the neighbour that keeps the phrase readable
    merged: list[list[str]] = []
    for ph in phrases:
        if merged and len(ph) < MIN_WORDS:
            merged[-1].extend(ph)
        else:
            merged.append(ph)
    return merged


def split_timeline(timeline: dict) -> dict:
    """Return a new timeline whose scenes are phrases of the original cards. Same words, same duration."""
    words = timeline.get("word_times") or []
    scenes = sorted(timeline.get("scenes", []), key=lambda s: float(s.get("at_s", 0)))
    total = round(float(timeline.get("duration_s", 0)) * 30)
    out: list[dict] = []
    for i, scene in enumerate(scenes):
        start = round(float(scene.get("at_s", 0)) * 30)
        end = round(float(scenes[i + 1]["at_s"]) * 30) if i + 1 < len(scenes) else total
        line_words = [w for w in words if start <= round(float(w["start_s"]) * 30) < end]
        if not line_words:
            out.append(dict(scene))
            continue
        groups = split_words([w["text"] for w in line_words])
        cursor = 0
        for gi, group in enumerate(groups):
            first = line_words[cursor]
            cursor += len(group)
            # a trailing comma belongs to the spoken clause, not to a headline: trim the display copy, and
            # compare word sequences with punctuation stripped (see the assertion below)
            phrase = " ".join(group).strip().rstrip(",;:")
            s = dict(scene)
            s["id"] = f"{scene['id']}p{gi}" if gi else scene["id"]
            s["at_s"] = float(first["start_s"])
            s["title"] = phrase
            s["narration"] = phrase
            s["detail"] = ""
            # the counter and the kicker belong to the line, so only its first phrase carries them
            if gi:
                s["eyebrow"] = ""
                s["kinetic_role"] = None
            out.append(s)
    # the sequence of spoken words must survive the split exactly
    before = [_clean(w["text"]) for w in words if _clean(w["text"])]
    after: list[str] = []
    for s in out:
        after.extend(_clean(w) for w in s["title"].split() if _clean(w))
    if before != after:
        raise AssertionError("phrase split changed the spoken words")
    timeline = dict(timeline)
    timeline["scenes"] = out
    timeline["phrase_split"] = {
        "cards_before": len(scenes),
        "cards_after": len(out),
        "max_words_per_card": max((len(s["title"].split()) for s in out), default=0),
        "rule": f"split at danda/comma, at most {MAX_WORDS} words per card, no one-word card",
    }
    return timeline


if __name__ == "__main__":
    import sys
    from pathlib import Path

    p = Path(sys.argv[1])
    t = split_timeline(json.loads(p.read_text()))
    p.write_text(json.dumps(t, ensure_ascii=False, indent=2))
    print(json.dumps(t["phrase_split"], ensure_ascii=False))
