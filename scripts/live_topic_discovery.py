"""Bounded official RSS discovery only. Never authorises claims, voice or render."""
import json,re,hashlib,datetime,urllib.request,urllib.parse,xml.etree.ElementTree as ET
from pathlib import Path
from html.parser import HTMLParser
DIRECTORIES=[('NASA','https://www.nasa.gov/rss-feeds/','nasa.gov'),('ESA','https://www.esa.int/articles/about-us/directorates/resources-and-services/rss-feeds','esa.int')]
class Links(HTMLParser):
 def __init__(self):super().__init__();self.links=[]
 def handle_starttag(self,tag,attrs):
  if tag=='a':
   a=dict(attrs)
   if a.get('href'):self.links.append(a['href'])
def allowed(url,domain):
 u=urllib.parse.urlsplit(url);h=u.hostname or ''
 return u.scheme=='https' and not u.username and not u.password and (h==domain or h.endswith('.'+domain))
def get(url,domain,cache):
 if not allowed(url,domain):raise ValueError('Non-allowlisted URL')
 key=hashlib.sha256(url.encode()).hexdigest();p=cache/(key+'.bin')
 if p.exists():return p.read_bytes()
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'KhabarBrain/1.0'}),timeout=30) as r:
  if not allowed(r.url,domain):raise ValueError('Non-allowlisted redirect')
  raw=r.read(2000001)
 if len(raw)>2000000:raise ValueError('Response exceeds 2MB')
 p.write_bytes(raw);return raw
def parse_feed(raw,org,domain):
 root=ET.fromstring(raw);out=[]
 for el in root.iter():
  if el.tag.split('}')[-1] not in ('item','entry'):continue
  fields={c.tag.split('}')[-1]:c for c in el}
  title=''.join(fields['title'].itertext()).strip() if 'title' in fields else ''
  link=fields.get('link');url='' if link is None else (link.get('href') or link.text or '').strip()
  date=next((''.join(fields[k].itertext()).strip() for k in ('pubDate','published','updated') if k in fields),'')
  if title and allowed(url,domain):out.append(dict(title=title,url=url,publisher=org,published=date,claim_status='UNVERIFIED lead only'))
 return out[:12]
def rank(leads,used=()):
 out=[]
 for x in leads:
  text=x['title'].lower()
  if x['url'] in used or re.search(r'\b(launch|live|administrator|contract|funding|award|election|minister|sport|astronaut)\b',text):continue
  score=sum(w in text for w in ('why','how','planet','moon','ocean','star','cloud','galaxy','sun','discover','strange'))
  out.append(dict(x,score=score))
 return sorted(out,key=lambda x:(-x['score'],x['url']))
def main():
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
 cache=a.out/'cache';cache.mkdir(exist_ok=True);leads=[];feeds=[]
 try:
  for org,url,domain in DIRECTORIES:
   raw=get(url,domain,cache);links=Links();links.feed(raw.decode('utf-8','replace'))
   options=list(dict.fromkeys(urllib.parse.urljoin(url,u) for u in links.links if re.search(r'/feed/?(?:\?|$)|\.rss(?:\?|$)|/rss/',u)))
   options=[u for u in options if allowed(u,domain)]
   # Prefer science feed where actually linked; no guessed endpoint.
   options.sort(key=lambda u:('science' not in u,u))
   if not options:raise ValueError(org+' official directory exposed no supported feed link')
   feed=options[0];items=parse_feed(get(feed,domain,cache),org,domain);feeds.append(dict(publisher=org,url=feed,count=len(items)));leads.extend(items)
  ranked=rank(leads)
  report=dict(status='discovery_only',feeds=feeds,candidates=ranked,selected=ranked[0] if ranked else None,checked_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),gate='STOP: requires two independent full-page quote checks per claim; not connected to voice/render',limits='two directories, one feed per organisation, 12 leads each, one request per URL, no retry or model')
 except Exception as e:
  (a.out/'failure.json').write_text(json.dumps(dict(status='stopped',reason=str(e),feeds=feeds)));raise
 (a.out/'discovery.json').write_text(json.dumps(report,indent=2));print('Discovered',len(ranked),'unverified leads; voice/render blocked')
if __name__=='__main__':main()
