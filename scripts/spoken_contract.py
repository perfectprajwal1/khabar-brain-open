"""Deterministic pre-voice hook/phrasing checks, not semantic truth approval."""
import re

import word_band as wb

def check(lines, long_form=False):
 errors=[]
 if long_form:
  count=sum(len(l['text'].split()) for l in lines)
  if not wb.in_band(count):
   # pk 2026-12-11 via main: the writer is told the budget it is measured against and re-asked when the
   # only failure is that window. The repair loop already re-asks; without the count in the reason the
   # re-ask was a guess. The window itself does not move, and this string is only ever a message.
   import os as _os
   _msg = 'New-story ' + wb.message(count)
   _target = _os.environ.get('KB_WORD_TARGET')
   # the env override only ever adds a target the band already allows; the band itself never moves
   if _target and _target.isdigit() and wb.in_band(int(_target)):
    _msg += ' (aim for about %s)' % _target
   errors.append(_msg)
  if not 6<=len(lines)<=11:errors.append('New-story script must contain6-11 lines')
 if not lines:return ['No script lines']
 hook=lines[0]['text'].strip();words=hook.split()
 if not 2<=len(words)<=7 or len(hook)>48 or any(len(w.strip('.,?!'))>18 for w in words):errors.append('Opening must be one complete 2-7 word spoken beat, <=48 characters, no word over18 characters')
 if len(re.findall(r'[.!?](?:\s|$)',hook))>1:errors.append('Opening must be one sentence')
 wrapped=[];line=''
 for word in words:
  if len((line+' '+word).strip())>18:wrapped.append(line);line=word
  else:line=(line+' '+word).strip()
 if line:wrapped.append(line)
 if len(wrapped)>3:errors.append('Opening exceeds three readable lines')
 if re.search(r'\d|\b(five|mile|safe|warning|never|always)\b',hook,re.I):errors.append('Opening requires protected explanatory visual; choose a non-numeric topic question instead')
 # Keep opening integrity instead of inventing a shorter factual claim here.
 if re.search(r"(?i)here.s a wild|here is a wild|did you know|remarkably|it.s important to note|totally different",' '.join(l['text'] for l in lines)):errors.append('Filler/formal or overbroad wording rejected')
 last=lines[-1]['text'].lower()
 if re.search(r'which heart.*(?:brain|using)|which brain.*heart',last):errors.append('Nonsensical engagement question rejected')
 if long_form and re.search(r'\bor\b',last):errors.append('New-story ending must not be an either/or engagement question')
 bodies=[set(re.findall(r'[a-z]+',l['text'].lower()))-{'the','a','an','it','is','that','this','and','to','of'} for l in lines[:-1]]
 for i,a in enumerate(bodies):
  for b in bodies[i+1:]:
   if a and b and len(a&b)/len(a|b)>.8:errors.append('Near-duplicate script lines rejected')
 from preview_policy import split
 return split(errors)[0]

LONG_CONTRACT='''NEW-STORY LENGTH BRIEF overrides older18-22 second/6-line/50-60 word defaults: plan at least30 seconds of natural narration. Draft80-90 words, accepted range75-95 words, in8-10 lines. The short2-7 word exact hook stays short. Expand only the evidence-backed body with clear distinct explanations already entailed by the ledger, each with its correct claim IDs. Do not invent extra facts, stretch with filler, repeat the same claim in different words, pad silence or slow down the voice. If the ledger cannot support enough distinct explanation, stop rather than fabricate. Count words after humanizing too. End with one natural experience question about the topic, no either/or choice, body-part wordplay or generic CTA. Word count is a planning estimate only; measured trimmed narration must still reach30 seconds or the run stops without automatic retry.'''
CONTRACT='''Opening contract: line1 is a separate complete spoken hook,2-7 words,48 characters maximum,one sentence,no word longer than18 characters. It must fit up to3 lines of18 characters without dropping any word. A short topic question is preferred; do not use digits or the protected words five,mile,safe,warning,never,always in this opening, as those require explanatory visuals instead of full-screen pop. A short topic question may have claims[]; a factual hook MUST keep its supporting claim IDs. Put long chemical/anatomical terms and explanations in body lines, never the hook. Do not put two sentences in the hook. Body lines may be7-12 words; the hook is exempt. Keep the complete evidence-backed body and its claim IDs, qualifiers and numbers. No invented claim, teaser promise, filler such as here is a wild one, formal adverbs, near-duplicate explanations or broad totally different language. Closing must be a sensible question about the actual topic/experience, no invented mechanism, no heart-brain wordplay. Do not add comment below unless requested. These constraints also apply after humanizing; never expand the short hook.'''

# 2026-12-11: the band inside this brief comes from word_band, so the prompt cannot drift from the validator that
# measures the draft against it. The literal above is kept readable; this replaces its length sentence with the
# one both languages derive from the same constant.
LONG_CONTRACT = LONG_CONTRACT.replace('Draft80-90 words, accepted range75-95 words', wb.length_brief('en'))
