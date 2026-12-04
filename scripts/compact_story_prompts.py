"""Compact role-specific prompts for the bounded new-story path.
Never include fetch bodies, provenance diagnostics or unrelated animation skills.
"""
import json
from spoken_contract import CONTRACT,LONG_CONTRACT
J=lambda x:json.dumps(x,ensure_ascii=False,separators=(',',':'))
def ledger(research,quotes=False):
 return {'topic':research['topic'],'do_not_state':research.get('do_not_state',[]),'claims':[{'id':c['id'],'text':c['text'],**({'sources':c['sources']} if quotes else {})} for c in research['claims']]}
def writer(research,emotions,hint=''):
 return CONTRACT+'\n'+LONG_CONTRACT+'\nUse conversational English, short clauses and contractions, no formal filler.\nEvidence ledger: '+J(ledger(research))+'\n'+hint+'\nReturn ONLY JSON {"lines":[{"n":1,"text":"...","claims":["c1"],"emotion":"curious","role":"hook"}]}. Use8-10 lines,75-95 words, sequential n, role hook/body/takeaway. Only genuine non-factual questions may have claims[]. Allowed emotions: '+J(emotions)
def humanizer(lines,research):
 return CONTRACT+'\n'+LONG_CONTRACT+'\nPolish these spoken English lines lightly, like telling a friend. Keep line count/order, n, claim IDs, emotion, role, facts, numbers and qualifiers. No added jokes, claims or guarantees. Return only JSON {"lines":[...]} matching input schema.\nInput:'+J(lines)+'\nPermitted claims:'+J(ledger(research))
def review(lines,research):
 return 'Review all English script lines against the exact fetched evidence below. Reject unsupported implications, stronger scope, causal leaps, changed quantities, repetition, and nonsense closing. Each entire proposition must be supported, not merely carry a claim ID. Uncited hook/closing must be a real nonfactual question. Chemical difference does not prove garlic never causes tears. Score opening criteria0-2: clarity,curiosity,nepal_relevance (universal appeal),payoff,speakable. Also answer two true/false gate questions: answer_leak is true when the opening line plus the first body line already state the final fact the script ends with; loop_closed is false when the script opens a question or gap that no spoken line answers before the last line. Return ONLY JSON {"scores":{"clarity":0,"curiosity":0,"nepal_relevance":0,"payoff":0,"speakable":0},"reasons":{},"misleading":false,"misleading_reason":"","answer_leak":false,"loop_closed":true,"claim_checks":[{"n":1,"supported":true,"reason":""}]}. Include every line in claim_checks.\nLedger:'+J(ledger(research,True))+'\nScript:'+J(lines)
def director(lines,icons):
 return 'Pick at most one relevant icon per line, max4 total, omit if no exact fit. Do not invent an icon. Return ONLY JSON {"popups":[{"n":1,"icon":"search"}]}. Allowed:'+J(icons)+'\nScript:'+J([{'n':l['n'],'text':l['text']} for l in lines])
