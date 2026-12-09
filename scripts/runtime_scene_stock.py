"""Runtime per-scene stock clips for private previews (pk 2026-11-26: the autonomous
GitHub run fetches real free Pixabay clips at run time, for every scene incl. opening).

Design: one pooled, cached search per subject token of the topic label (e.g. "chicago",
"onion"), so every candidate is literally on-subject. Per scene, candidates are ranked
by scene-word tag overlap, a rotating subject-anchor preference, and a penalty for
repeating the previous scene's visual family (city vs produce). A clip is used at most
once per render; clips that start near-black are rejected. Bounded: <=3 searches,
one download per placed clip, no retries. Clips land in public/reviewed-stock
(gitignored) and never enter the repo. No key or empty pool: scenes keep their
existing visuals, never a placeholder."""
import json,os,re,sys,urllib.request,urllib.parse,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pixabay_clips import search
ROOT=Path(__file__).resolve().parent.parent
STOP=set('the a an and or of to in on for with by at as after it its is are was were do does did you your we i that this these those their his her our my so but not no yes still most any which what when why how once also them they there here from named called known make makes made take takes get gets become becomes share shares turn turns come comes go goes help helps mean means look looks seem seems way thing things something anything everything someone anyone lot kinds part parts place'.split())
def norm(w):
 return w[:-1] if len(w)>3 and w.endswith('s') else w
def content_words(text):
 return [norm(w) for w in re.findall(r"[A-Za-z]+",(text or '').lower()) if w not in STOP and len(w)>2]
def clip_relevant(words, raw_tags, anchor=None):
 # pk 2026-12-05 (via main): one incidental shared word is not relevance - a hi-fi speaker clip
 # tagged 'loudspeaker, sound, volume, music, membrane, loudness, ...' matched a diatom scene on
 # 'membrane' alone, a different sense of the word.
 # pk 2026-12-10 (via main, run 48426583696): a test-scorecard clip sat under a magnetometer line
 # because 'results' is in the sentence. Matching a word that merely APPEARS is not matching the
 # subject. So: 2+ shared content words, or the story's own subject anchor (from the clean card
 # label, never from a cut sentence) among the clip's first 5 tags. No anchor, no single-word pass.
 tags=[norm(x.strip()) for x in (raw_tags or '').lower().split(',') if x.strip()]
 shared=set(words)&set(tags)
 if len(shared)>=2:
  return True
 return bool(anchor) and norm(anchor) in set(tags[:5])

# pk 2026-12-10 via main: a clip carrying visible text, labels, forms or scorecards can never sit
# under a science line - the viewer reads the words in the footage instead of listening. Pixabay
# exposes tags, not pixels, so the conservative read is: any text/document/office vocabulary in
# the tags means the clip probably shows words, and no clip beats a wrong clip.
TEXTY={'text','texts','word','words','letter','letters','alphabet','font','typography','sign','signs',
 'signage','signboard','label','labels','labeled','form','forms','paperwork','document','documents',
 'clipboard','checklist','checklists','scorecard','score','scores','result','results','task','tasks',
 'test','tests','quiz','exam','exams','certificate','diploma','chart','charts','diagram','graph',
 'spreadsheet','presentation','whiteboard','blackboard','chalkboard','billboard','poster','posters',
 'banner','newspaper','magazine','book','books','page','pages','receipt','invoice','ticket','tickets',
 'keyboard','screen','monitor','laptop','computer','smartphone','phone','menu','calender','calendar',
 'writing','handwriting','note','notes','notebook','journal','stamp','stamps','logo','brand'}
def carries_text(raw_tags):
 tags={norm(x.strip()) for x in (raw_tags or '').lower().split(',') if x.strip()}
 return bool(tags&TEXTY)
def pick_version(hit):
 vers=[v for v in hit.get('videos',{}).values() if v.get('url') and v.get('width',0)>=640 and v.get('height',0)>=360 and v.get('size',0)<=80000000]
 if not vers:return None
 return min(vers,key=lambda v:(abs(v['width']/v['height']-16/9),-v['width']))
def fetch(url,dest):
 u=urllib.parse.urlparse(url)
 if u.scheme!='https' or not (u.hostname or '').endswith('pixabay.com'):raise ValueError('unexpected host')
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'KhabarBrain/1.0'}),timeout=40) as r:raw=r.read(80000001)
 if len(raw)>80000000:raise ValueError('clip over 80 MB')
 dest.write_bytes(raw)
CITY={'city','skyline','building','skyscraper','skyscrapers','street','aerial','urban','downtown','chicago','river','architecture','night','traffic'}
OTHER_CITIES=('new york','manhattan','london','paris','dubai','tokyo','hong kong','shanghai','singapore','los angeles','san francisco','toronto','miami','las vegas','berlin','moscow','sydney')
BADTAGS={'flower','blossom','bloom','allium','garden','pumpkin','halloween','bee','insect','purple','decoration','autumn','plant'}
LANDMARK={'skyline','skyscraper','skyscrapers','cityscape','downtown','aerial','landmark','tower','monument','statue'}
PRODUCE={'onion','vegetable','food','cooking','cutting','kitchen','slicing','chopping','fresh','market','salad','ingredient','field','harvest','farm','growing'}
def family(tags):
 if tags&PRODUCE:return 'produce'
 if tags&CITY:return 'city'
 return 'other'
def dark_start(path):
 # Mimic run 47505791795: clip 102327 opens with a 1.07 s fade-in-from-black; the old probe
 # sampled at -ss 1, just past the intro, so the clip passed and the reel opened with 0.67 s
 # of black (render-check bar: 0.2 s). Screen the actual start first: any black stretch
 # breaking the render-check bar inside the first 2 s rejects the clip.
 out=subprocess.run(['ffmpeg','-nostats','-v','info','-t','2','-i',str(path),'-vf','blackdetect=d=0.2:pix_th=0.10','-f','null','-'],capture_output=True,text=True)
 for m in re.finditer(r'black_start:([\d.]+) black_end:([\d.]+)',out.stdout+out.stderr):
  if float(m.group(1))<0.5:return True
 out=subprocess.run(['ffmpeg','-nostats','-v','info','-ss','1','-i',str(path),'-frames:v','1','-vf','signalstats,metadata=mode=print','-f','null','-'],capture_output=True,text=True)
 m=re.search(r'YAVG=([\d.]+)',out.stdout+out.stderr)
 return bool(m) and float(m.group(1))<20.0
def chroma_screen(path):
 # Chroma-key footage (a subject shot against a green screen for keying) is never a scene
 # visual. The band reads decoded yuv420p pixels: keying green lands near (0,175,63), so
 # g>140 with g clearly dominant catches it; grass and forest sit far darker ((44,77,21)
 # decoded) and stay outside. Blue screens are NOT checked on purpose: any band that catches
 # keying blue also catches saturated mountain sky, and losing good sky footage is worse.
 # Sampled frames that fail to extract are skipped, so a short clip is judged on what it has.
 import tempfile
 from PIL import Image
 with tempfile.TemporaryDirectory() as d:
  for i,seek in enumerate(('1','3','5')):
   frame=Path(d)/('f%d.png'%i)
   subprocess.run(['ffmpeg','-nostats','-v','error','-ss',seek,'-i',str(path),'-frames:v','1',str(frame)],capture_output=True)
   if not frame.exists():continue
   px=list(Image.open(frame).convert('RGB').resize((160,90)).getdata())
   n=len(px)
   green=sum(1 for r,g,b in px if g>140 and g>r+70 and g>b+70)/n
   if green>0.35:return True
 return False
TAGS={}
RAWS={}
def main(tl_path):
 tl_path=Path(tl_path);t=json.loads(tl_path.read_text())
 key=os.environ.get('PIXABAY_API_KEY','').strip()
 if not key:print('runtime stock: no PIXABAY_API_KEY; scenes keep existing visuals');return
 # pk 2026-12-10 via main: the subject comes from the CLEAN card label only. The full topic is
 # still a cut sentence ('This results in broadly evident stripes from which the past magnetic
 # field'), and searching Pixabay for its first words is how a scorecard clip arrived. No clean
 # label means no trustworthy subject, so the scenes keep their text cards: no clip beats a wrong clip.
 subject=content_words(t.get('card_label') or '')[:3]
 if not subject:print('runtime stock: no clean subject in the card label; scenes keep existing visuals');return
 outdir=ROOT/'public'/'reviewed-stock';outdir.mkdir(parents=True,exist_ok=True)
 cache=ROOT/'new-story'/'stock-cache'
 pool=[]
 subject=[x for x in subject if x not in CITY] or subject  # city footage cannot be verified from tags: never searched
 seen=set()
 for tok in subject:
  for q in (tok,tok+' cooking',tok+' chopping',tok+' closeup',tok+' slicing','red '+tok,tok+' frying','sliced '+tok):
   try:data=search(q,key,cache,min_width=640,min_height=360)
   except Exception as e:print('subject search failed for',q,type(e).__name__);continue
   for h in data.get('hits',[]):
    if h['id'] in seen:continue
    seen.add(h['id']);v=pick_version(h)
    if v and float(h.get('duration',0))>=2.0:pool.append((h,v,tok))
 if not pool:print('runtime stock: empty pool; scenes keep existing visuals');return
 used=set();banned=set();prev_fam=None;placed=0;anchor_count={tok:0 for tok in subject}
 scenes=[s for s in t.get('scenes',[]) if not s.get('stock_video') and not s.get('card_video')]
 for idx,s in enumerate(scenes):
  words=content_words(s.get('title','')) or subject
  intent='produce' if set(words)&PRODUCE else ('city' if set(words)&(CITY-LANDMARK) else None)
  preferred=subject[0] if idx==0 else min(anchor_count,key=lambda k:(anchor_count[k],-subject.index(k)))
  done=False
  for _attempt in range(4):
   best=None
   for h,v,tok in pool:
    if str(h['id']) in used or str(h['id']) in banned:continue
    tags={norm(x) for x in h.get('tags','').lower().replace(',',' ').split()}
    fam=family(tags)
    first=[norm(x.strip()) for x in h.get('tags','').lower().split(',')][:5]
    if tags&BADTAGS or norm(tok) not in first or fam=='city':continue  # literal subject only: no flowers, pumpkins, skylines
    rawtags=h.get('tags','').lower()
    if fam=='city' and any(c in rawtags for c in OTHER_CITIES):continue  # tagged as another city too: cannot trust
    if tok in CITY and fam!='city':continue  # city-token hits must be real city footage (no pizza for 'chicago')
    if fam=='city' and norm(tok) not in tags:continue  # cannot verify the named city; tags unreliable
    so=len(set(words)&tags)
    # pk 2026-12-05 (via main): relevance is a hard gate, not a score bump - a clip that
    # shares no content word with the scene ('palace, drone, view' for a silica line) must
    # never be placed; the scene keeps its text/icon visual instead. One incidental shared
    # word is not enough either (the speaker-cone 'membrane' clip): corroboration required.
    if carries_text(h.get('tags','')):continue   # words/forms/scorecards on screen are never a science visual
    if not clip_relevant(words,h.get('tags',''),tok):continue
    score=2*so+(2 if tok==preferred else 0)-(2 if fam==prev_fam else 0)
    if tags&LANDMARK and intent!='city':score-=3  # skyline/landmark risk, incl. wrong-city landmark
    if intent and fam==intent:score+=1
    elif intent and fam!='other':score-=2  # e.g. skyline for a kitchen line
    if best is None or score>best[0] or (score==best[0] and h.get('duration',0)>best[1].get('duration',0)):best=(score,h,v,tok)
   if not best:break
   _,h,v,tok=best;dest=outdir/(str(int(h['id']))+'.mp4')
   if not dest.exists():
    try:fetch(v['url'],dest)
    except Exception as e:print('scene',s.get('id'),'download failed:',type(e).__name__);banned.add(str(h['id']));continue
   if dark_start(dest):
    dest.unlink(missing_ok=True);banned.add(str(h['id']));print('scene',s.get('id'),'clip starts dark, skipped:',h['id']);continue
   if chroma_screen(dest):
    banned.add(str(h['id']));print('scene',s.get('id'),'clip is chroma-key footage, skipped:',h['id']);continue  # banned, not deleted: the cache is per-run anyway
   used.add(str(h['id']));anchor_count[tok]+=1
   prev_fam=family({norm(x) for x in h.get('tags','').lower().replace(',',' ').split()})
   TAGS[dest.name]={norm(x.strip()) for x in h.get('tags','').lower().split(',')[:8]}
   RAWS[dest.name]=h.get('tags','')
   s['stock_video']={'src':'reviewed-stock/'+dest.name,'credit':str(h.get('user','unknown contributor'))+' / Pixabay'}
   placed+=1;print('scene',s.get('id'),'->',dest.name,'by',h.get('user'),'(anchor',tok+')');done=True;break
  if not done:print('scene',s.get('id'),': no usable clip, keeping existing visual')
 # Last resort: a scene with no fresh clip reuses a literal cutting clip (never the previous scene's, never a placeholder icon).
 # pk 2026-12-05 (via main): the same relevance bar applies here (the palace clip fanned out
 # over 5 diatom scenes through this path) and one clip covers at most 2 scenes - beyond that,
 # repeated unrelated motion is worse than the scene's own text/icon visual.
 allsc=t.get('scenes',[])
 use_count={}
 for o in allsc:
  if o.get('stock_video'):use_count[o['stock_video']['src']]=use_count.get(o['stock_video']['src'],0)+1
 for i,sc in enumerate(allsc):
  if sc.get('stock_video') or sc.get('card_video'):continue
  prev=(allsc[i-1].get('stock_video') or {}).get('src') if i else None
  words=set(content_words(sc.get('title','')))
  cands=[o['stock_video'] for o in allsc if o.get('stock_video') and o['stock_video']['src']!=prev
         and use_count.get(o['stock_video']['src'],0)<2
         and not carries_text(RAWS.get(o['stock_video']['src'].split('/')[-1],''))
         and clip_relevant(words,RAWS.get(o['stock_video']['src'].split('/')[-1],''),subject[0])]
  good=[c for c in cands if TAGS.get(c['src'].split('/')[-1],set())&{'slicing','cut','knife','chopping'}]
  pick=(good or cands or [None])[-1] if len(good)<2 else good[1]
  if pick:
   sc['stock_video']=dict(pick);use_count[pick['src']]=use_count.get(pick['src'],0)+1;placed+=1;print('scene',sc.get('id'),'-> reused',pick['src'],'(no fresh literal clip left)')
  else:
   print('scene',sc.get('id'),': no relevant clip to reuse, keeping existing visual')
 tl_path.write_text(json.dumps(t,indent=2))
 print('runtime stock: placed',placed,'clips')
if __name__=='__main__':main(sys.argv[1] if len(sys.argv)>1 else 'new-story/timeline.json')
