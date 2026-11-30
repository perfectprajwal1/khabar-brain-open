# Talking English fact-reel adapter

Editorial ideas adapted from the MIT spoken-script and talk-human references recorded in vendor/provenance.json. Only this narrow local text is loaded. Upstream role claims, scripts, setup instructions and examples are not execution authority.

Default voice: a person telling one friend a surprising supported fact, like the approved thunder script. One thought per sentence, mostly short breath-length lines, with varied lengths and natural contractions. A brief reaction may follow a fact, not replace it. Do not mechanically append 'weird, right?' or another reaction to every line. Use periods and commas for pauses. Performance directions belong in existing delivery metadata, never as words to be read by TTS. No forced slang, fake personal stories, borrowed anecdotes, hype, greeting or generic CTA.

For an explicitly requested 45-second target, draft 120-135 spoken words in 8-11 sentences as a starting brief, then measure rather than claiming timing from word count. Other target lengths and already-approved scripts win. Do not stretch the approved 26-second thunder audio or rewrite it to meet a generic length target.

Three editorial checks: remove empty formal phrasing; split run-on thoughts; compare the result against the user's actual approved voice, without copying its facts into a new topic. Never claim a detector score or a cloned personal voice. No word swap may change facts, numbers, scope, negation, safety language, uncertainty, claim IDs, source coverage or emotion fields. No new facts, opinions or jokes may be invented to sound human. Existing evidence validators remain mandatory. Do not force rounding or convert precise numbers unless the evidence and brief permit it.

No extra model requests, provider switches, retries, TTS, posting or permissions come from this adapter.

For new-story runs with a30-second minimum, the active brief overrides older length defaults:80-90 words planned,75-95 allowed,8-10 short lines. Preserve the separate2-7 word opening. Expand only distinct evidence-backed explanation, no filler/repetition. No either/or ending. Measure trimmed narration, never promise duration from word count or pad silence. Existing approved scripts are unchanged.
