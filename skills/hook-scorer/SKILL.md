# Hook scorer

Draft prompt for a later editorial step. This score is a heuristic, not a view forecast.

Evaluate the opening line on:
- Clarity on first hearing.
- Curiosity without withholding essential context.
- Universal appeal: would a general viewer care (the key name stays nepal_relevance for compatibility; location is irrelevant under this criterion).
- A specific, supported payoff.
- Whether it can be spoken naturally in about two seconds.

## Scoring anchors (pk '3 yes' 2026-12-05, GLM glm10 Decision 2)

Score by these anchors, not by the criterion names. nepal_relevance stays as the key name for compatibility; under its universal-appeal definition, judge general-viewer interest.

CLARITY: 2 = a first-time viewer could repeat the idea back after one hearing. 1 = understandable but needs a second listen. 0 = ambiguous, jargon-loaded, or a sentence fragment with no verb.

CURIOSITY: 2 = opens one specific gap the viewer wants closed, and withholds the answer. 1 = mildly interesting but no clear gap. 0 = a flat statement that closes the gap itself. Vagueness never earns curiosity: the gap must be specific.

UNIVERSAL APPEAL (key name nepal_relevance): judge whether a general viewer would care, not whether the subject is in Nepal. 2 = any viewer can react to it once they hear it (a living thing doing something surprising, a familiar process with a strange twist). 1 = engaging mainly for viewers already interested in the subject. 0 = the framing only works for a specialist niche. Location is irrelevant under this criterion. Worked example: "Which animals are mimicked?" over a mimic-octopus ledger scores 2, because one animal impersonating others is something every viewer can react to; a 0 under the old "intended Nepali audience" reading is the exact misread this anchor removes.

PAYOFF: 2 = the script contains a spoken line that answers the hook, and you can point at it. 1 = the script partly addresses what the hook opens. 0 = the hook promises something no line delivers. For a question hook, the answer lines are the cited body lines.

SPEAKABLE: 2 = says naturally in one breath, about two seconds. 1 = speakable with a stumble or restart. 0 = reads like written text or is a tongue-twister.

Give a short score and reason for each criterion. Reject or rewrite any hook that is misleading, unsupported, or promises more than the script delivers, regardless of its total score. Do not predict views or virality from the score.

## Automatic gate
Scores are 0 to 2 for clarity, curiosity, nepal_relevance (universal appeal), payoff, speakable (total 10). The validator rejects a draft with a total under 7, any misleading flag, or a hook over 14 words. On the composed path the brain gets ONE swap to a composer-built alternate hook plus one re-score (2026-12-05); the alternate passed contract, viral, drift, topic and uniqueness checks at compose time, and the 7/10 bar is unchanged. Otherwise the run stops and reports the scores, so no extra quota is spent.
