"""Compact role-specific prompts for the bounded new-story path.
Never include fetch bodies, provenance diagnostics or unrelated animation skills.
"""
import json
from spoken_contract import CONTRACT,LONG_CONTRACT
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
Evidence ledger. The quotes below are the exact words each cited line must draw from: """+J(ledger(research,quotes=True))+'\n'+hint+'\nReturn ONLY JSON {"lines":[{"n":1,"text":"...","claims":["c1"],"emotion":"curious","role":"hook"}]}. Use8-10 lines,75-95 words, sequential n, role hook/body/takeaway. Only genuine non-factual questions may have claims[]. Allowed emotions: '+J(emotions)
def humanizer(lines,research):
 # GLM 2026-12-05: the drop-only word rule now applies on ALL paths (it used to be appended
 # only on the discovered-fact path in brain.py; that append is removed). Prompt-only
 # hardening: the quote-support gate itself is unchanged. The 75-95 word band is restated
 # because the model kept breaking it (2026-12-04 private run: word count and schema errors).
 return CONTRACT+'\n'+LONG_CONTRACT+"""
REWRITE RULES (each one is checked by code, none is ever relaxed):
- Cited lines (claims[]): keep every fact, number, qualifier, name, negation and scope word of the input line. Or rebuild the line only from that claim's quoted words, in the quote's order: dropping words to shorten is fine, adding or replacing content words is not. Never add only, first, most, about, around, nearly, almost, always, never, every, largest, biggest unless the input line already has them.
- Uncited lines are free: conversational, contractions, short.
- Keep the total word count between 75 and 95. Keep line count, order, n, claim IDs, emotion and role.
Polish like telling a friend; no added jokes, claims or guarantees. Return only JSON {"lines":[...]} matching input schema.
Input:"""+J(lines)+'\nPermitted claims:'+J(ledger(research))
def review(lines,research):
 return 'Review all English script lines against the exact fetched evidence below. Reject unsupported implications, stronger scope, causal leaps, changed quantities, repetition, and nonsense closing. Each entire proposition must be supported, not merely carry a claim ID. Uncited hook/closing must be a real nonfactual question. Chemical difference does not prove garlic never causes tears. Score opening criteria0-2: clarity,curiosity,nepal_relevance (universal appeal),payoff,speakable. Also answer two true/false gate questions: answer_leak is true when the opening line plus the first body line already state the final fact the script ends with; loop_closed is false when the script opens a question or gap that no spoken line answers before the last line. Return ONLY JSON {"scores":{"clarity":0,"curiosity":0,"nepal_relevance":0,"payoff":0,"speakable":0},"reasons":{},"misleading":false,"misleading_reason":"","answer_leak":false,"loop_closed":true,"claim_checks":[{"n":1,"supported":true,"reason":""}]}. Include every line in claim_checks.\nLedger:'+J(ledger(research,True))+'\nScript:'+J(lines)
def director(lines,icons):
 return 'Pick at most one relevant icon per line, max4 total, omit if no exact fit. Do not invent an icon. Return ONLY JSON {"popups":[{"n":1,"icon":"search"}]}. Allowed:'+J(icons)+'\nScript:'+J([{'n':l['n'],'text':l['text']} for l in lines])
