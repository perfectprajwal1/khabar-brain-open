"""Fetched-text quote bank. Models select IDs, never supply quote text or URLs."""
import re,hashlib

def quote_bank(pages):
 out={}
 for pi,page in enumerate(pages):
  # Preserve fetched punctuation and exact text. Only bounded complete sentences.
  for si,match in enumerate(re.finditer(r'[^.!?\n]+[.!?](?:["\u201d\u2019])?',page['text'])):
   text=match.group().strip()
   if 20<=len(text)<=220:
    key=f'p{pi}s{si}'
    out[key]={'publisher':page['publisher'],'url':page['url'],'quote':text,'page_sha256':hashlib.sha256(page['text'].encode()).hexdigest()}
 return out

def resolve(value,bank):
 if not isinstance(value,dict) or not isinstance(value.get('claims'),list):raise ValueError('Expected claims object')
 result={**value,'claims':[]}
 for c in value['claims']:
  refs=c.get('quote_ids',[])
  if not 1<=len(refs)<=2 or len(set(refs))!=len(refs) or any(r not in bank for r in refs):raise ValueError('Need one or two unique valid fetched quote IDs')
  if 'sources' in c:raise ValueError('Model-supplied quotes/URLs refused; select quote IDs only')
  result['claims'].append({'id':c['id'],'text':c['text'],'sources':[{k:bank[r][k] for k in ['publisher','url','quote']} for r in refs]})
 return result

def compact_bank(bank,topic,max_bytes=3200):
 """Topic-ranked, publisher-balanced sentences with immutable original IDs."""
 import json
 terms=set(re.findall(r'[a-z]{4,}',topic.lower()))-{'what','when','does','make','makes','that','this','with','your','have'}
 groups={}
 for key,row in bank.items():
  score=len(terms & set(re.findall(r'[a-z]{4,}',row['quote'].lower())))
  groups.setdefault(row['publisher'],[]).append((score,key,{'publisher':row['publisher'],'quote':row['quote']}))
 for rows in groups.values():rows.sort(key=lambda x:(-x[0],x[1]))
 selected={};index=0
 while any(index<len(rows) for rows in groups.values()):
  for rows in groups.values():
   if index>=len(rows):continue
   _,key,row=rows[index];candidate={**selected,key:row}
   if len(json.dumps(candidate,ensure_ascii=False,separators=(',',':')).encode())<=max_bytes:selected=candidate
  index+=1
 return {key:bank[key] for key in selected}
