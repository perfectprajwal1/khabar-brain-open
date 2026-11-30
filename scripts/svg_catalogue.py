"""Pinned SVG retrieval for explicitly licensed Bioicons/OpenMoji. No fuzzy fallbacks."""
import json,hashlib,re,urllib.parse,xml.etree.ElementTree as ET
from pathlib import Path
from fluent_search import ROOT,fetch,select

def catalog(name):
 if name not in ('bioicons','openmoji'):raise ValueError('Unknown catalogue')
 return json.loads((ROOT/'assets/animated/catalogues'/f'{name}.json').read_text())
def retrieve(name,entry,cache,get=fetch):
 cat=catalog(name)
 if entry not in cat['assets']:raise ValueError('Unpinned SVG')
 url='https://raw.githubusercontent.com/'+cat['repo']+'/'+cat['commit']+'/'+urllib.parse.quote(entry['path'],safe='/')
 cache=Path(cache);cache.mkdir(parents=True,exist_ok=True);p=cache/(entry['git_blob_sha']+'.svg')
 raw=p.read_bytes() if p.exists() else get(url,2*1024*1024)
 if hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()!=entry['git_blob_sha']:raise ValueError('SVG blob mismatch')
 # Never render active SVG content or external dependencies.
 text=raw.decode('utf8')
 if re.search(r'<!DOCTYPE|<!ENTITY|@import',re.sub(r'xmlns(?::[a-z]+)?=[\"\'][^\"\']*[\"\']','',text),re.I):raise ValueError('Unsupported external SVG content')
 tree=ET.fromstring(text)
 for node in tree.iter():
  tag=node.tag.split('}')[-1].lower()
  if tag in ('script','foreignobject','image','iframe','audio','video'):raise ValueError('Unsupported active/embedded SVG')
  for key,value in node.attrib.items():
   key=key.split('}')[-1].lower()
   if key.startswith('on') or (key=='href' and not value.startswith('#')) or ('url(' in value and re.search(r'url\(\s*[\x22\x27]?(?!#)',value)):raise ValueError('External SVG reference')
 p.write_bytes(raw)
 m={**entry,'source_url':url,'commit':cat['commit'],'sha256':hashlib.sha256(raw).hexdigest(),'modified':False,'motion':'whole-artwork scale only'}
 (cache/(entry['git_blob_sha']+'.json')).write_text(json.dumps(m,indent=2));return text,m

def credit(m):
 if m['license']=='CC-BY-SA-4.0':return 'OpenMoji: '+m['subject']+' by '+m['creator']+' / OpenMoji, CC BY-SA4.0 (https://creativecommons.org/licenses/by-sa/4.0/). Artwork unchanged; layout motion added. Source: '+m['source_url']
 licenses={'CC-BY-4.0':'https://creativecommons.org/licenses/by/4.0/','CC-BY-3.0':'https://creativecommons.org/licenses/by/3.0/','CC0-1.0':'https://creativecommons.org/publicdomain/zero/1.0/','MIT':'https://opensource.org/license/mit'}
 return 'Bioicons: '+m['subject']+' by '+m['creator']+', '+m['license']+' ('+licenses[m['license']]+'). Artwork unchanged; layout motion added. Source: '+m['source_url']
