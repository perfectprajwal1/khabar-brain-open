"""Compact role-specific prompts for the bounded new-story path.
Never include fetch bodies, provenance diagnostics or unrelated animation skills.
"""
import json,os
from spoken_contract import CONTRACT,LONG_CONTRACT

# GLM glm10 Decision 2 (2026-12-05): rubric anchors, appended to the scoring prompt ONLY when
# the workflow sets KB_HOOK_ANCHORS=1 (pk approval pending). Bar, criteria and weights untouched.
HOOK_ANCHORS = ('\nScore each criterion 0,1,2 by these anchors: clarity (2 = repeats back after one hearing, 0 = fragment or jargon); '
 'curiosity (2 = one specific gap, answer withheld, 0 = flat statement); '
 'nepal_relevance means universal appeal, would a general viewer care (2 = any viewer can react, e.g. an animal impersonating others; 0 = specialist framing; location irrelevant); '
 'payoff (2 = the script has a line that answers the hook, name it, 0 = promises something no line delivers); '
 'speakable (2 = one breath about two seconds). Use the key name nepal_relevance exactly.'
# Calibrated scoring pairs from this pipeline's own labeled runs (GLM glm11 item 1: own-score
# calibration is rubric anchoring, never bar moving). Appended with HOOK_ANCHORS, same flag.
 ' Calibrated examples: a 6/10 hook: "Much of the sequencing of diatom genes?" scored clarity 2, '
 'curiosity 1, nepal_relevance 0, payoff 1, speakable 2 - it names the subject but opens no specific gap '
 'and no single spoken line answers it pointably. A 7/10 hook: "By transfusing these traits together?" '
 'scored clarity 2, curiosity 2, nepal_relevance 0, payoff 1, speakable 2 - it opens one specific gap '
 '(what does transfusing these traits do?) that a cited body line then closes.')

# GLM glm10 Decision 3 (2026-12-05): closed-inventory reviewer rule for uncited fixed lines,
# appended ONLY when the workflow sets KB_FIXED_LINES=1 (pk approval pending). Fail-closed: a
# novel uncited line fails by default; only the named fixed lines can ever pass.
FIXED_LINES_NOTE = ('\nFIXED AND UNCITED LINES. Two support rules, applied per line:'
 '\n- Cited lines (claims[] non-empty): unchanged. The entire proposition must be carried by that line\'s cited quotes.'
 '\n- Uncited lines (claims[] empty): these are code-vetted fixed lines only (the mid-reel re-hook, the closing sign-off, or one approved reaction phrase from the fixed library). Judge each one on exactly ONE question, and mark supported=true only if it holds: "This line states no fact, no number, no date, no name, no cause, and no scope word (only, most, first, never, every, always) that the cited claims above do not carry." Do not judge an uncited line\'s wording against the quotes: its wording is deliberately not from the quotes. Mark supported=false when the line states something factual or scope-limiting the claims do not carry, AND ALWAYS when the uncited line is not one of the approved fixed lines. One check per uncited line; length, style and repetition of fixed phrases are checked by code and are not your concern.'
 '\nThe approved reaction phrases are exactly: "And that is the strange part." / "It does not stop there." / "Picture that for a moment." / "That detail is worth a pause." / "And there is more."'
 # mimic run 47495301001: the scorer marked the repo's own REHOOK and SIGNOFF unsupported - the
 # note named them as categories but never quoted them. Quote both verbatim (source of truth:
 # validator/viral_rules.py REHOOK / SIGNOFF, pk's standing rule 2026-11-27).
 '\nThe mid-reel re-hook is exactly: "But that\'s not the full story."'
 '\nThe closing sign-off is exactly: "What should we explain next? Comment below."')

def fixed_lines_writer_note():
 # 2026-12-12: the code gate (_fixed_lines_errors in brain.py, active whenever the workflow sets
 # KB_FIXED_LINES=1) refuses any uncited line that is not one of the approved fixed strings and requires the
 # last line to be the sign-off word for word, but only the REVIEWER prompt ever quoted those strings. The
 # writer was told "uncited lines are free", so its draft could not pass: run 48875049785 was rejected twice
 # (line 9 not an approved fixed line; last line not the sign-off) and every reel fell back to the composer,
 # which is where the filler lines 4 and 6 come from. The writer now sees the same closed inventory.
 import viral_rules as _vr
 from fact_composer import FIXED_LIBRARY as _FL
 lib = ' / '.join('"%s"' % x for x in _FL)
 return ('\nFIXED LINES (checked by code, word for word; nothing here may be paraphrased):'
         '\n- The LAST line must be exactly: "%s"' % _vr.SIGNOFF +
         '\n- The mid-reel re-hook, if you use one, must be exactly: "%s"' % _vr.REHOOK +
         '\n- Every other line with claims[] empty must be exactly one of these approved reaction phrases: ' + lib +
         '\n- No other uncited line is allowed. If a line cannot carry a claim, cut it or cite it. '
         'Use at most one re-hook and at most one reaction phrase.'
         # The validators exempt these two uncited roles by name; a writer that invents its own role name
         # ('re-hook', 'reaction') was refused as an unsupported statement (venus run, 2026-12-12).
         '\nROLE NAMES (checked by code): hook for line 1, body for a cited line, rehook for the mid-reel re-hook, '
         'fixed for an approved reaction phrase, takeaway for the last line. Use these exact words.')

def _fixed_note():
 return fixed_lines_writer_note() if os.environ.get('KB_FIXED_LINES')=='1' else ''
J=lambda x:json.dumps(x,ensure_ascii=False,separators=(',',':'))
def ledger(research,quotes=False):
 return {'topic':research['topic'],'do_not_state':research.get('do_not_state',[]),'claims':[{'id':c['id'],'text':c['text'],**({'sources':c['sources']} if quotes else {})} for c in research['claims']]}
def writer(research,emotions,hint=''):
 # GLM 2026-12-05 (pk: "Ask glm how to fix it for any new reel in future"): the writer now
 # SEES the quoted evidence its cited lines are judged against, plus the strict word rule.
 # The old compact prompt showed no quotes and no containment rule, so the model could not
 # comply with a rule it was never given against evidence it never saw (2026-12-04 private
 # run: writer-added 'only', 'first', 'about', 'Earth' killed the story at the humanizer).
 return CONTRACT+'\n'+LONG_CONTRACT+"""
WRITING RULES (each one is checked by code, none is ever relaxed):
- A cited line (claims[]) must be built from the words of that claim's quoted evidence, in the quote's order. You may DROP words to shorten and make it speakable. Never ADD or REPLACE a content word. Never add a scope or hedge word (only, first, most, about, around, roughly, approximately, nearly, almost, always, never, every, largest, biggest) unless the quotes say it.
- Copy every number digit for digit exactly as the quotes write it.
- Uncited lines (genuine non-factual questions, reactions) are free: conversational, contractions, short.
Use conversational English, short clauses and contractions, no formal filler.
LINE SHAPE (main 2026-12-12, on the flat first draft): do not open every line with the attribution. The hook carries NO attribution at all. Put the attribution at the END of a line ("Venus spins slowly, the opposite way to most planets, NASA says"), or state it ONCE for a run of lines and leave the rest bare. No two consecutive lines may open with the same word. A citation in front of every sentence reads like a report, not a person talking.
EMOTIONS (checked by code): the hook may use any allowed emotion. From line 2 on, any line that contains a number or a name may only use neutral, confident or warm. A closing line that is a question is free. Use at least four different emotions across the script, and never put the same emotion on three lines in a row.
COUNT BEFORE YOU RETURN: add up the words across all of your lines. If the total is under75 or over95, revise the body (with explanations the ledger already supports, never filler and never a repeated claim) until the total is inside75-95, then return. Put that final count in the top-level field word_count. A draft under75 words is refused before it is voiced, so an uncounted draft wastes the run.
Evidence ledger. The quotes below are the exact words each cited line must draw from: """+J(ledger(research,quotes=True))+'\n'+hint+'\nReturn ONLY JSON {"word_count":0,"lines":[{"n":1,"text":"...","claims":["c1"],"emotion":"curious","role":"hook"}]}. Use8-10 lines,75-95 words, sequential n, role hook/body/takeaway. Only the approved fixed lines below may have claims[]. Allowed emotions: '+J(emotions)+_fixed_note()
def humanizer(lines,research):
 # GLM 2026-12-05: the drop-only word rule now applies on ALL paths (it used to be appended
 # only on the discovered-fact path in brain.py; that append is removed). Prompt-only
 # hardening: the quote-support gate itself is unchanged. The 75-95 word band is restated
 # because the model kept breaking it (2026-12-04 private run: word count and schema errors).
 return CONTRACT+'\n'+LONG_CONTRACT+"""
REWRITE RULES (each one is checked by code, none is ever relaxed):
- Cited lines (claims[]): keep every fact, number, qualifier, name, negation and scope word of the input line. Or rebuild the line only from that claim's quoted words, in the quote's order: dropping words to shorten is fine, adding or replacing content words is not. Never add only, first, most, about, around, nearly, almost, always, never, every, largest, biggest unless the input line already has them.
- Uncited lines are free: conversational, contractions, short.
- A line that is one of the fixed lines (the closing sign-off, the mid-reel re-hook, an approved reaction phrase) must come back word for word, unchanged.
- Return exactly one output line for every input line, with the same n. Never merge, split, add or drop a line: a different line count is rejected outright and the whole rewrite is thrown away.
- Keep the total word count between 75 and 95. Keep line count, order, n, claim IDs, emotion and role.
- From line 2 on, a line that contains a number or a name keeps a neutral, confident or warm emotion.
Polish like telling a friend; no added jokes, claims or guarantees. Return only JSON {"lines":[...]} matching input schema.
Input:"""+J(lines)+'\nPermitted claims:'+J(ledger(research))+_fixed_note()
def review(lines,research):
 p='Review all English script lines against the exact fetched evidence below. Reject unsupported implications, stronger scope, causal leaps, changed quantities, repetition, and nonsense closing. Each entire proposition must be supported, not merely carry a claim ID. Uncited hook/closing must be a real nonfactual question. Chemical difference does not prove garlic never causes tears. Score opening criteria0-2: clarity,curiosity,nepal_relevance (universal appeal),payoff,speakable. Also answer two true/false gate questions: answer_leak is true when the opening line plus the first body line already state the final fact the script ends with; loop_closed is false when the script opens a question or gap that no spoken line answers before the last line. Return ONLY JSON {"scores":{"clarity":0,"curiosity":0,"nepal_relevance":0,"payoff":0,"speakable":0},"reasons":{},"misleading":false,"misleading_reason":"","answer_leak":false,"loop_closed":true,"claim_checks":[{"n":1,"supported":true,"reason":""}]}. Include every line in claim_checks.\nLedger:'+J(ledger(research,True))+'\nScript:'+J(lines)
 if os.environ.get('KB_HOOK_ANCHORS')=='1':p+=HOOK_ANCHORS  # anchors + calibrated pairs
 if os.environ.get('KB_FIXED_LINES')=='1':p+=FIXED_LINES_NOTE
 return p
def director(lines,icons):
 return 'Pick at most one relevant icon per line, max4 total, omit if no exact fit. Do not invent an icon. Return ONLY JSON {"popups":[{"n":1,"icon":"search"}]}. Allowed:'+J(icons)+'\nScript:'+J([{'n':l['n'],'text':l['text']} for l in lines])
