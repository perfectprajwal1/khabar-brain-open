"""Decisions of record, dated, with the reason and how to change them.

main 2026-12-12, relaying pk's standing instruction ("make it automatic, it must work automatic, we don't have
time"): the remaining news-path calls are the agent's to make and to record here, not to hold the chain open for.
Each entry is one line of reason so pk can read the list and change any of them. Changing one is a one-line edit
to the constant named in `where` plus its test; nothing else reads this module.
"""

# 2026-12-12 - which publishers may carry a news claim. Two INDEPENDENT publishers, strict lane only, verbatim
# claims, numbers and negation enforced (fact_rules). Reason: a Nepali audience needs Nepali publishers, and the
# reserve's approved list (bbc.com, nature.com, nasa.gov ...) names almost none of them.
NEWS_PUBLISHERS_2026_12_12 = {
    'bbc.com': 'BBC Nepali: the reserve already approves BBC; its Nepali service is the same org',
    'onlinekhabar.com': 'Nepal news, 55 items per feed read, bodies 4k+ chars, free feed, no key',
    'setopati.com': 'Nepal news, free feed, the second source that made the first automatic pick a Nepal story',
    'kathmandupost.com': 'Nepal news in English, 40 items per feed read, free feed, no key',
    # 2026-12-12, main's yes (under pk's "stop bringing me decisions"). Measured: with the four above, a whole day's
    # supply was ONE two-publisher story and it yielded three propositions against a four-proposition floor;
    # Ratopati's free feed carried two more real pairs that day (Home Minister hospitalised, 6 propositions;
    # Gatlhung's tin roofs, 8). Evidence does not move: a claim from it still needs a second independent publisher
    # carrying it and a verbatim quote, and a false title-pair dies at evidence. Remove this line and the matching
    # entry in validator/fact_rules.py together.
    'ratopati.com': 'Nepal news, 30 items per feed read, free feed, no key (main 2026-12-12)',
}

# 2026-12-12 - the news/politics block is scoped, not deleted: reserve only, and bilingual. Reason: the block was
# written for the evergreen science reserve, and a news channel that refuses news is a contradiction; an
# English-only block let Nepali claims about an election pass a rule that only read English.
POLITICS_BLOCK_2026_12_12 = {'applies_to': ('reserve',), 'languages': ('en', 'ne')}

# 2026-12-12 - the Devanagari evidence gate is merged. Reason: the gate could not read the language the channel
# publishes in (every Nepali claim answered 'Empty claim'), and reading it does not lower the bar: numbers,
# negation, verbatim wording and the two-source minimum all still bite.
DEVANAGARI_GATE_2026_12_12 = {'merged': True, 'lane': 'strict'}

# 2026-12-12 - scenes are fills only, no stroke, and no baseline under the ground. Reason: a stroke is the shape
# of a standalone object (the arrow); a scene that ends on a line reads as a chart. GLM's review, applied.
SCENE_CRAFT_2026_12_12 = {'fills_only': True, 'baseline': False}

# 2026-12-12 - the bar for wiring the news path into the posting path. Reason: one reel that passes every gate on
# its own, from a real news story, with a written script and at least one drawing, is the only proof that the
# path works without a person in it.
WIRING_BAR_2026_12_12 = 'a reel that passes every gate on its own, from a real news story, with a script and a drawing'

# 2026-12-12 - the evidence lane is a SWITCH, both readings available, default strict until pk answers.
# pk 2026-12-09 12:11: "Loosen it" - read as the two sources together covering the full claim, not each sentence stated
# word for word by both. Asked again 2026-12-11, unanswered, and the code drifted back to verbatim-in-both. Set
# KB_EVIDENCE_LANE=paraphrase for the loose reading, =strict (or unset) for the current one. One constant, not a rewrite.
EVIDENCE_LANE_2026_12_12 = {'switch': 'KB_EVIDENCE_LANE', 'default': 'strict', 'values': ('strict', 'paraphrase'),
                            'pk_quote': 'Loosen it (2026-12-09 12:11)', 'open_question': 'is paraphrase the lawful reading?'}
# 2026-12-12 - the NEWS reel body needs FOUR distinct propositions, not six. main decided it under pk's "stop bringing me
# decisions". The reel stays 30 seconds and 75-95 words (pk's rule); only the number of propositions changes, carried in
# fewer, fuller sentences. Evidence untouched: four propositions still each need their quote, and a story that yields two
# is refused rather than padded. Reserve path unchanged.
NEWS_BODY_MATERIAL_2026_12_12 = {'propositions': 4, 'path': 'news', 'unchanged': '30 s, 75-95 words'}

# 2026-12-12 - the voice content check cannot gate a Nepali reel with any free ASR we have, and it stays as it is.
# Measured on run 48947277928's voice.mp3 (8 lines, 67 words, frozen sign-off, validator green): whisper small heard
# 0 of 8 lines (run 48945635079's audio), whisper medium heard 2 of 8 (lines 2 and 6), and the fallback TTS take heard
# 0 of 8. The audio says the words; the ASR does not write Nepali closely enough to prove it. main 2026-12-12:
# "If it does not, tell me the numbers and stop, and the check stays as it is with the fact recorded that no free ASR
# we have can gate Nepali." The 0.60 bar and the every-line rule are unchanged; choosing a hosted ASR, a weaker
# Nepali check, or shipping without the check is pk's decision, not a code change.
VOICE_GATE_NEPALI_2026_12_12 = {'gate_unchanged': True, 'bar': 0.60, 'every_line': True,
                                'small': '0 of 8 heard', 'medium': '2 of 8 heard (lines 2, 6)',
                                'fallback_route': '0 of 8 heard', 'blocked_decision': 'hosted ASR, weaker Nepali check, or none'}
