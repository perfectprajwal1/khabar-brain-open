"""Conservative automatic evidence acceptance, not general semantic entailment."""
import re
from decimal import Decimal

# 2026-12-12 (main, relayed from pk): the gate was not strict on Nepali, it was BLIND.
# tokens() matched [a-z]+|\d+ only, so 'राप्रपाको महाधिवेशन आजदेखि' produced no tokens at all and both
# full_quote_support and full_quote_support_paraphrase answered 'Empty claim' for every Nepali claim -
# refused before their content was looked at. Nothing about the rules changes here; the tokenizer simply
# sees the language the channel publishes in.
#  * Devanagari letters and combining marks are words: \u0900-\u0963 and \u0971-\u097F. The danda and
#    double danda (0964, 0965) and the abbreviation sign (0970) are PUNCTUATION and are excluded, or '।'
#    would tokenize as a word and an empty Nepali claim would pass the gate. Digits 0966-096F are folded to
#    ASCII before matching so a number stays a number.
#  * Devanagari digits are folded to ASCII, so '५' is the token '5'. That is what makes numbers bite in
#    Nepali: the number becomes an ordinary content token, and the existing ordered-proposition rule
#    already requires every claim token to appear in the quote.
_DEVANAGARI_DIGITS = str.maketrans('०१२३४५६७८९', '0123456789')
_TOKEN_RE = re.compile(r"\d+(?:\.\d+)?|[a-z]+(?:'[a-z]+)?|[\u0900-\u0963\u0971-\u097F]+")

def tokens(text):
 return _TOKEN_RE.findall(text.lower().replace('\u2019',"'").translate(_DEVANAGARI_DIGITS))

# Negation must bite in Nepali too, or a claim and a quote that disagree about the polarity of the same
# event would pass on identical wording. Deliberately conservative: only tokens that can only negate.
# 'नै' is emphatic ('यही नै'), not a negator, and is NOT here.
NEGATORS={'not','no','never','without',"doesn't","cannot","can't",
          'छैन','छैनन्','होइन','हुँदैन','गर्दैन','गर्दैनन्','सक्दैन','दिँदैन','थिएन','भएन','पर्दैन',
          'चाहिँदैन','कहिल्यै','बिना','नभएको','नगरेको','अभाव','न'}

UNIT_ALIASES={
 's':'second','sec':'second','secs':'second','seconds':'second',
 'min':'minute','mins':'minute','minutes':'minute','hrs':'hour','hours':'hour',
 'days':'day','weeks':'week','months':'month','years':'year',
 'milligrams':'mg','grams':'g','kilograms':'kg','milliliters':'ml','millilitres':'ml',
 'liters':'litre','litres':'litre','meters':'metre','metres':'metre','miles':'mile',
 'percent':'percent','percentage':'percent','celsius':'celsius','fahrenheit':'fahrenheit',
 # length / mass / speed beyond the original table (pk 2026-12-04 quote-first: strict on
 # numbers AND units - these make quantities() see common science units at all)
 'kilometers':'kilometre','kilometres':'kilometre','centimeters':'centimetre','centimetres':'centimetre',
 'millimeters':'millimetre','millimetres':'millimetre','feet':'foot','inches':'inch',
 'yards':'yard','tons':'ton','tonnes':'tonne','pounds':'pound','lbs':'pound','ounces':'ounce','oz':'ounce',
 'watts':'watt','kilowatts':'kilowatt','megawatts':'megawatt','volts':'volt','parsecs':'parsec','degrees':'degree'}

def quantities(text):
 ts=tokens(text.replace('%',' percent'));out=[]
 for i,t in enumerate(ts[:-1]):
  if re.fullmatch(r'\d+(?:\.\d+)?',t):
   unit=UNIT_ALIASES.get(ts[i+1],ts[i+1])
   if unit in set(UNIT_ALIASES.values())|{'hour','minute','second','day','week','month','year','metre','mile','mg','g','kg','ml','litre'}:out.append((t,unit))
 return set(out)

def canonical_tokens(text):
 ts=tokens(text.replace('%',' percent'));out=[];i=0
 conversions={'second':('time_s',1),'minute':('time_s',60),'hour':('time_s',3600),'mg':('mass_mg',1),'g':('mass_mg',1000),'kg':('mass_mg',1000000),'ml':('volume_ml',1),'litre':('volume_ml',1000)}
 while i<len(ts):
  if i+1<len(ts) and re.fullmatch(r'\d+(?:\.\d+)?',ts[i]):
   unit=UNIT_ALIASES.get(ts[i+1],ts[i+1]);conversion=conversions.get(unit)
   if conversion:
    kind,factor=conversion;number=Decimal(ts[i])*factor
    out.extend([format(number.normalize(),'f'),kind]);i+=2;continue
  out.append(ts[i]);i+=1
 return out

# Reviewed lexical forms only. Preserve order, causality, negation and scope.
FORMS={'onions':'onion','eyes':'eye','enzymes':'enzyme','releases':'release','released':'release','releasing':'release','cutting':'cut','tearing':'tear','tears':'tear','causes':'cause','caused':'cause','causing':'cause','triggers':'trigger','triggered':'trigger','forms':'form','formed':'form','contains':'contain','fibers':'fiber','produces':'produce','produced':'produce','chopping':'chop','chopped':'chop','poops':'poop','cubes':'cube','cubed':'cube','sleeping':'sleep'}
FUNCTION={'a','an','the'}

def proposition_tokens(text):
 # Rewrite only an explicit equivalent active/passive release construction.
 text=re.sub(r'(?i)an? enzyme called ([a-z-]+) is released (?:when|by) cutting (?:an? )?onions?',r'cut onion release enzyme called \1',text)
 return [FORMS.get(t,t) for t in canonical_tokens(text) if t not in FUNCTION]

def _ordered_subsequence(wanted,got):
 it=iter(got)
 return all(any(t==g for g in it) for t in wanted)

def _unordered_containment(wanted,got):
 from collections import Counter
 have=Counter(got)
 return all(have[t]>=n for t,n in Counter(wanted).items())

def full_quote_support_paraphrase(claim,quotes,min_quotes=2,allow_reorder=False,topic=''):
 """Controlled paraphrase acceptance for discovered facts (pk 2026-12-04 'Yes lose',
 relayed by main). Each source must still support the claim with ALL of the claim's
 content tokens IN ORDER after the same lexical normalization, negation check and
 number/unit conversion checks as full_quote_support - but the tokens need not form
 one contiguous run, so a source that states the fact in its own words still counts.
 Pack and NASA-ledger facts keep full_quote_support; this variant is used only on the
 discovered-fact path.

 allow_reorder (pk 2026-12-09 'yes if need', via main; trigger: researcher runs
 48219214206 + 48220375297 - genuine two-source pairs died ONLY on word order):
 a quote whose tokens contain every claim content token in ANY order also counts.
 This is the smallest relaxation that lets genuine paraphrase pass: the two-source
 requirement, number/quantity equality, negation match and full token presence are
 all unchanged - a missing or extra content token, a different number or a flipped
 negation still rejects. Without allow_reorder, token-set overlap without order is
 never acceptance (the 2026-12-04 rule).

 Union coverage (pk 2026-12-09 'Loosen it', via main; trigger evidence: wombat /
 crow / otter top runs 48227722638, 48228584495, 48230097493 - every claim had 2+
 independent fetched sources and still failed, because no SINGLE excerpted quote
 repeats a whole claim): when no quote alone carries the full proposition, the
 claim still passes if EVERY proposition token appears in the UNION of its
 independent sources' quotes. Tokens already stated by the topic itself (the
 subject, e.g. the animal an excerpted wombat article never renames) are exempt.
 Numbers, negation, the two-source minimum and per-quote checks are untouched -
 the union only covers wording, never missing numbers."""
 errors=[];wanted=proposition_tokens(claim);cq=quantities(claim)
 if not wanted:return ['Empty claim']
 from collections import Counter
 union=Counter()
 for q in quotes:union|=Counter(proposition_tokens(q))
 topic_ts=set(proposition_tokens(topic)) if topic else set()
 # Connectives carry no truth content; only the union lane ignores them (the
 # per-quote ordered/containment checks above still see every token).
 CONNECTIVES={'and','to','of','is','are','was','were','has','have','had','its','their','they','so','or','while','from','that','this','it','as','at','by','be','been','even','because','more'}
 def union_covers():
  return all(union[t]>=n or t in topic_ts or t in CONNECTIVES for t,n in Counter(wanted).items())
 for i,quote in enumerate(quotes):
  got=proposition_tokens(quote)
  neg=lambda ts:any(t in NEGATORS for t in ts)
  if neg(wanted)!=neg(got):errors.append(f'source{i+1}: negation mismatch')
  canonical_quantities=lambda ts:{tuple(ts[j:j+2]) for j in range(len(ts)-1) if ts[j+1] in {'time_s','mass_mg','volume_ml'}}
  convertible=canonical_quantities(wanted)<=canonical_quantities(got)
  if cq-quantities(quote) and not convertible:errors.append(f'source{i+1}: number-unit pair missing or mismatched')
  if not _ordered_subsequence(wanted,got) and not (allow_reorder and (_unordered_containment(wanted,got) or union_covers())):
   errors.append(f'source{i+1}: ordered proposition tokens missing (controlled paraphrase)')
 if len(quotes)<min_quotes:errors.append(f'{min_quotes} full-proposition supporting quotes required')
 return errors

def full_quote_support(claim,quotes,min_quotes=2):
 """Controlled paraphrase acceptance, not general semantic entailment.
 Require the entire ordered proposition in each source after reviewed lexical
 normalization. Never use token-set overlap or the writer's own yes/no verdict.
 """
 errors=[];wanted=proposition_tokens(claim);cq=quantities(claim)
 if not wanted:return ['Empty claim']
 for i,quote in enumerate(quotes):
  got=proposition_tokens(quote)
  neg=lambda ts:any(t in NEGATORS for t in ts)
  if neg(wanted)!=neg(got):errors.append(f'source{i+1}: negation mismatch')
  canonical_quantities=lambda ts:{tuple(ts[j:j+2]) for j in range(len(ts)-1) if ts[j+1] in {'time_s','mass_mg','volume_ml'}}
  convertible=canonical_quantities(wanted)<=canonical_quantities(got)
  if cq-quantities(quote) and not convertible:errors.append(f'source{i+1}: number-unit pair missing or mismatched')
  if not any(got[j:j+len(wanted)]==wanted for j in range(len(got)-len(wanted)+1)):
   errors.append(f'source{i+1}: full ordered action/proposition unsupported; requires review')
 if len(quotes)<min_quotes:errors.append(f'{min_quotes} full-proposition supporting quotes required')
 return errors

def normalize_script(value, fallback=None):
 if isinstance(value,list):value={'lines':value}
 if not isinstance(value,dict) or not isinstance(value.get('lines'),list):raise ValueError('Writer must return a lines object or bare line list')
 # 2026-12-12: the humanizer's first answer is occasionally schema-invalid - a line that drops its role, or
 # renumbers - and one bad answer burned the topic's whole call budget (run 48923450434: "validator crashed in
 # stage humanizer on attempt 0: ValueError: Invalid writer line schema at1", then the budget was gone). When the
 # stage is a REWRITE of lines we already hold, the structure can come from the input: n, claims, emotion and
 # role are not the model's to change, and the humanizer's own validator rejects any change to claims anyway.
 # Nothing is loosened: the text still has to be a non-empty string, and a line the input does not have still fails.
 if fallback:
  for i,line in enumerate(value['lines'],1):
   if not isinstance(line,dict):continue
   src=next((f for f in fallback if str(f.get('n'))==str(i)),None)
   if not src:continue
   if not isinstance(line.get('n'),int):line['n']=i
   for k in ('claims','emotion','role'):
    if k not in line or line.get(k) is None:line[k]=src.get(k)
 for i,line in enumerate(value['lines'],1):
  if not isinstance(line,dict) or line.get('n')!=i or not isinstance(line.get('text'),str) or not line['text'].strip() or not isinstance(line.get('claims'),list) or not all(isinstance(c,str) for c in line['claims']) or not isinstance(line.get('emotion'),str) or not isinstance(line.get('role'),str):
   raise ValueError(f'Invalid writer line schema at{i}')
 # 2026-12-12: the validators exempt exactly two uncited roles by name - 'rehook' (the mid-reel re-hook) and
 # 'fixed' (an approved reaction phrase, only when KB_FIXED_LINES=1). The writer prompt now names them, but a
 # model that writes 're-hook' or 'reaction' was silently treated as an unsupported statement and the whole
 # written draft died at the validator (run of venus-nasa-facts, 2026-12-12: lines 3 and 5). Map the spellings
 # onto the canonical roles. A 'reaction' line only becomes 'fixed' when its text IS one of the approved fixed
 # phrases, so this cannot smuggle an invented statement into the exemption.
 _ALIAS = {'re-hook': 'rehook', 're_hook': 'rehook', 'rehook': 'rehook', 'hook': 'hook', 'body': 'body',
           'takeaway': 'takeaway', 'closing': 'takeaway', 'outro': 'takeaway', 'signoff': 'takeaway',
           'sign-off': 'takeaway', 'sign_off': 'takeaway', 'fixed': 'fixed'}
 for line in value['lines']:
  role = str(line.get('role', '')).strip().lower()
  if role in _ALIAS:
   line['role'] = _ALIAS[role]
  elif role in ('reaction', 'reaction-phrase', 'reaction_phrase'):
   try:
    from fact_composer import FIXED_LIBRARY
    if line.get('text', '').strip() in FIXED_LIBRARY:
     line['role'] = 'fixed'
   except Exception:
    pass
 return value
