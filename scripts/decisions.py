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

# 2026-12-12 - ratopati.com joins the approved news publishers (main's yes, under pk's "stop bringing me decisions").
# Reason, measured: with bbc.com, onlinekhabar.com, setopati.com and kathmandupost.com the whole day's supply was ONE
# two-publisher story, and it yielded three propositions against the four-proposition floor. Ratopati's free feed
# carried two more real pairs that day (Home Minister hospitalised, 6 propositions; Gatlhung's tin roofs, 8).
# Evidence does not move: a claim still needs a second independent publisher carrying it and a verbatim quote, and a
# false pair dies at evidence. Remove this line and the entry in validator/fact_rules.py together.
NEWS_PUBLISHERS_2026_12_12 = {'added': 'ratopati.com', 'approved_by': 'main',
                               'reason': 'one two-publisher story for a whole day; two more real pairs with Ratopati'}
