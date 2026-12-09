"""Voice cleanup filter chains for the TTS voice, applied before lip-sync.

Two generic jobs:
 1. LEAD_TRIM cuts leading near-silence/ramp before the first word, so the hook
    pops inside the 1 s quality gate. The Lumbini voice (2026-12-04) opened with
    a ~1.2 s soft ramp (-63 dB rising) that the middle-silence trim never
    touches; the aligner then placed the first word at 1.18 s and the hook-pop
    gate refused the reel. -40 dB is gentler than a hard speech cut so a soft
    first phoneme survives; start_duration 0.04 s keeps the cut to the lead-in.
 2. MIDDLE_TRIM shortens long TTS pauses (1.4-1.8 s measured on the Venus v1)
    to natural sentence pauses (kept at about 0.3 s; squeezing to 0.12 s made speech rushed, 2026-12-09).
"""
LEAD_TRIM = 'silenceremove=start_periods=1:start_duration=0.04:start_threshold=-40dB'
MIDDLE_TRIM = 'silenceremove=stop_periods=-1:stop_duration=0.40:stop_threshold=-45dB:stop_silence=0.30'
VOICE_CLEAN = LEAD_TRIM + ',' + MIDDLE_TRIM
