"""Does the voice actually say the lines? The coverage check, with the language fixed (main, audit 2026-12-12).

The check transcribed every reel as English and tokenized with `[a-z']+`. On a Nepali reel both halves fail the same
way: whisper-as-English returns words the tokenizer cannot match, the Nepali line tokenizes to an empty list, and an
empty list scored 1.0 - so every Nepali reel passed without the check meaning anything.

Kept out of brain.py so it can be tested without running a build: brain.py is a script that executes on import.
"""
import re

# main 2026-12-12: "whisper medium for Nepali only, keep the 0.60 bar and the every-line rule exactly as they are."
# Measured on run 48945635079's voice.mp3: whisper-small wrote line 1 "गत्लाङको पहिचान किन हराउँदै छ?" as
# "गद्लांको पट्चान किनो हरावदैसा?", which scored 0.00 to 0.22 exact coverage on every line against a 0.60 bar, so the
# check failed the whole reel while the audio said the words. The bar and the rule do not move; the ASR gets a model
# that can read the language. English keeps small.
# Measured after that change (run 48947277928, 8 lines, 67 words): medium heard 2 of 8 lines, small heard 0 of 8 on the
# run before it, and the fallback TTS take heard 0 of 8. So no free ASR we have can gate a Nepali reel yet; the bar and
# the every-line rule are unchanged and the choice of a hosted ASR or a weaker Nepali check is pk's (decisions.py,
# VOICE_GATE_NEPALI_2026_12_12).
ASR_MODEL = {'ne': 'medium'}


def model_for(lang):
    """The whisper model the coverage check transcribes with, by spoken language."""
    return ASR_MODEL.get(lang or 'en', 'small')


def voice_tokens(text):
    """The words the coverage check counts: the evidence gate's own tokenizer, so Devanagari is a word like any other."""
    from strict_evidence import tokens as _tokens
    return [t for t in _tokens(text) if len(t) > 3]


def voice_word_counts(words):
    from collections import Counter
    return Counter(t for w in words for t in voice_tokens(w))


def coverage(text, have):
    toks = voice_tokens(text)
    return (sum(1 for t in toks if have.get(t, 0) > 0) / len(toks)) if toks else 1.0


def join_hyphens(text):
    """whisper-small collapses hyphens ('nano-scale' -> 'nanoscale'); a line also passes on the joined reading."""
    return re.sub(r"([A-Za-z])-([A-Za-z])", r"\\1\\2", text)


def voice_missing_lines(lines, have, joined=join_hyphens):
    """Line numbers whose words the voice did not say. `have` is a Counter from voice_word_counts."""
    missing = []
    for l in lines:
        cov = max(coverage(l['text'], have), coverage(joined(l['text']), have))
        if cov < 0.6:
            missing.append(l['n'])
    return missing
