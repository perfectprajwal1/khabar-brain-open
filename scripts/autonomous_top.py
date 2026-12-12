"""Autonomous CPU chain: tries EVERY admitted story until one produces a video.
pk 2026-11-26: 'its should not stop, it should not fail'. A failed story is logged
(failure-log.json signature) and the next story is tried. The run stops only on
blocked_by_quota (all providers rate-limited; reported plainly) or when every
admitted story failed (reasons in failure-log + topic_attempts)."""
import sys,json,runpy,re
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
# pk 2026-12-10 via main (settled: every reel Nepali, English kept as a switch): the top builds the
# language the post config allows instead of always English. The English pipeline and every gate still
# run (--lang en); --post-lang only re-voices the verified lines afterwards, so the Nepali reel carries the
# same claim ids and the same word-for-word match behind them.
try:
 _post_lang=str(json.loads((ROOT/'assets/auto_post.json').read_text()).get('language') or 'ne')
except Exception:
 _post_lang='ne'
if _post_lang not in ('en','ne'):
 _post_lang='ne'
sys.path.insert(0,str(ROOT/'scripts'))
from pick_fact import pick
from evidence_gate import evaluate
from request_checkpoint import Checkpoints
import sourcepack
sourcepack.UA={'User-Agent':'KhabarBrain/1.0 (https://github.com/perfectprajwal1/khabar-brain-open; contact via repo issues)'}
out=Path('new-story');out.mkdir(exist_ok=True)
from trend_hooks import prepare as prepare_trends
import os
# A trend-source hiccup must not kill the run before any fact is judged: prepare() already
# wrote trend-selection.json with status source-error; degrade to no hint and continue.
try:
 trend=prepare_trends(out,os.environ.get('YOUTUBE_TRENDS_API_KEY'))
except Exception as _trend_exc:
 trend=None
 _trend_err='trend source failed, continuing without a hint: '+type(_trend_exc).__name__+': '+str(_trend_exc)[:150]
else:
 _trend_err=None
os.environ['KB_TREND_REPORT']=str((out/'trend-selection.json').resolve())
history=json.loads((ROOT/'assets/facts/used_history.json').read_text())
import blocked_topics,source_blocked
excluded={'venus','ice','lightning','cleft','thunder'}|set(history['completed_preview_topics'])|set(blocked_topics.active_blocked(history))|set(source_blocked.active_excluded(history))
def _save_history():
 # Cooldown metadata (gate_blocked_since, source_blocked_since) must reach disk so the
 # workflow's persist step can commit it; the used mark itself is owned by the post step.
 (ROOT/'assets/facts/used_history.json').write_text(json.dumps(history,indent=2,ensure_ascii=False)+'\n')
# pk 2026-12-04 'so it never fails' (pick 1 via main): merge the verified reserve into the
# pack FIRST (runner-local write, like discovery's apply; consumption lands in used_history),
# so a daily run with reserve stock never depends on same-day live discovery luck.
_log=[]
if _trend_err:_log.append({'topic':'trend','status':'error','tier':'C','reasons':[_trend_err]})
_reserve_ids=set()
try:
 _resp=ROOT/'assets/facts/reserve.json'
 if _resp.exists():
  _res=json.loads(_resp.read_text()).get('facts',[])
  _pack=json.loads((ROOT/'assets/facts/fact_pack.json').read_text())
  _have={f['id'] for f in _pack['facts']}
  import datetime as _dt
  _today=_dt.datetime.utcnow().date()
  def _live(f):
   exp=f.get('expires')
   if not exp:return True
   try:return _dt.date.fromisoformat(exp)>=_today
   except ValueError:return False
  _fresh=[f for f in _res if f.get('id') not in _have and f.get('id') not in excluded and _live(f)]
  if _fresh:
   _pack['facts']+=_fresh
   (ROOT/'assets/facts/fact_pack.json').write_text(json.dumps(_pack,indent=1,ensure_ascii=False))
   _log.append({'topic':'reserve','status':'ok','tier':'C','merged':[f['id'] for f in _fresh]})
   _reserve_ids={f['id'] for f in _fresh}
  else:_reserve_ids=set()
except Exception as _exc:
 _reserve_ids=set()
 _log.append({'topic':'reserve','status':'error','reasons':[str(_exc)[:150]]})
ranked=[(score,fid) for score,fid in pick(excluded) if fid not in excluded]
# main 2026-12-11: a run spent twenty-two attempts on discovered topics carrying one to three propositions before
# a verified pack fact was even tried. The pack is verified and rich, so it goes first; discovery stays in the
# chain behind it, which is how the pool refills.
# read the pack here, before the reserve merge and before any discovery merges into it: this is the set of facts
# that were verified before this run started, and it is what ranks first.
_SEED_PACK_IDS={f['id'] for f in json.loads((ROOT/'assets/facts/fact_pack.json').read_text())['facts']}
_pack_ids=set(_SEED_PACK_IDS)
# Rank by MATERIAL, not by provenance. The pack has grown to include facts earlier runs discovered, so
# "in the pack" no longer means "verified and rich"; what matters is whether the fact carries enough distinct
# propositions to fill the body without padding.
try:
 import pack_enrichment as _pe
 _rich={fid for fid in _pack_ids if fid in facts and len(_pe.propositions(facts[fid])) >= _pe.REQUIRED}
except Exception:
 _rich=set()
_ranked_pack=[t for t in ranked if t[1] in _rich]
_ranked_disc=[t for t in ranked if t[1] not in _rich]
if _ranked_pack and _ranked_disc:
 _log.append({'topic':'ranking','status':'ok','pack_first':len(_ranked_pack),'discovered_after':len(_ranked_disc)})
ranked=_ranked_pack+_ranked_disc
# pk 2026-12-11 via main: a topic that has never been tried must not sit behind topics that have already
# failed five times and eat the run's text budget before it is reached. Freshly merged reserve facts are
# ranked first; the evidence gate, the writer and every other gate still decide, this only changes order.
if _reserve_ids:
 ranked=sorted(ranked,key=lambda t:0 if t[1] in _reserve_ids else 1)
# 2026-12-12: a news story arrives as its own one-fact pack (assets/facts/news_pack.json). When KB_NEWS_PACK is
# set that pack is the candidate set, so the fact can be admitted by id; the reserve path is untouched when it is
# empty. Without this the news fact was never in `facts`, so the id filter returned nothing and the run reported
# "no admitted story" while a perfectly good story sat in the pack.
_news_pack=os.environ.get('KB_NEWS_PACK') or ''
_pack_path=(ROOT/_news_pack) if _news_pack else (ROOT/'assets/facts/fact_pack.json')
facts={f['id']:f for f in json.loads(_pack_path.read_text())['facts']}
only=os.environ.get('KB_ONLY_FACT')
if only:
 ranked=[(score,fid) for score,fid in pick(set()) if fid==only]
 if not ranked and only in facts:
  ranked=[(0,only)]
elif _news_pack:
 ranked=[(0,fid) for fid in facts]
# 2026-12-11: discovery MERGES its candidates into fact_pack.json during the run, so by ranking time a discovered
# topic is indistinguishable from a verified pack fact and my first ranking attempt reordered nothing. This
# snapshot is the pack as it stood before this run added anything, which is the thing that should rank first.
from fact_pack_audit import admitted as audit_admitted
import failure_log,quota_state
admit_ok,admit_bad=audit_admitted(list(facts.values()))
admitted_ids={f['id'] for f in admit_ok}
skipped_facts=[{'topic':fid,'status':'pack-audit-skipped','reasons':problems} for fid,problems in admit_bad if fid in dict(ranked)]
log=[]
log.extend(_log)
# Admission rejects must reach the grow queue too, not only topic_attempts.json (GLM audit fix 4).
for _fid,_problems in admit_bad:
 if _fid in dict(ranked):
  failure_log.record(out,_fid,'admission','A01','; '.join(str(p) for p in _problems)[:400])
# pk 2026-12-01 'it should pick automatically any topic': when every approved fact is used,
# discover new ones FIRST (model proposes, live sources decide, same gates), then rank again.
if (not _news_pack) and (not any(fid in admitted_ids for _,fid in ranked)):
 try:
  import discover_facts
  new=discover_facts.discover(out,maxn=int(os.environ.get('KB_DISCOVERY_MAX','8')),apply=True)
  if new:
   facts={f['id']:f for f in json.loads((ROOT/'assets/facts/fact_pack.json').read_text())['facts']}
   admit_new,_=audit_admitted([f for f in facts.values() if f['id'] in {c['id'] for c in new}])
   admitted_ids|={f['id'] for f in admit_new}
   ranked=[(s,fid) for s,fid in pick(excluded) if fid not in excluded]
   log.append({'topic':'discovery','status':'ok','accepted':[c['id'] for c in new]})
  else:
   log.append({'topic':'discovery','status':'empty','reasons':['no candidate passed the gates']})
 except Exception as exc:
  if type(exc).__name__=='Stop':raise
  log.append({'topic':'discovery','status':'error','reasons':[type(exc).__name__+': '+str(exc)[:200]]})
checkpoints=Checkpoints(out/"requests")
_fallbacks=[]
def fetch(url):
 raw=checkpoints.run("source:"+url,lambda:sourcepack.get(url))
 if sourcepack.FALLBACKS:
  # Provenance: an archived copy answered for this URL; the run artifacts must say so.
  _fallbacks.extend(sourcepack.FALLBACKS)
  sourcepack.FALLBACKS.clear()
  (out/'source-fallbacks.json').write_text(json.dumps(_fallbacks,indent=2))
 return sourcepack.page_text_from_raw(url,raw)
def check(f):
 report=evaluate(f,fetch)
 (out/('evidence-'+f['id']+'.json')).write_text(json.dumps(report,indent=2))
 return dict(ok=report['ok'],reasons=[r for c in report['claims'] for r in c['reasons']],semantic_status=report['semantic_status'])
# Fallback ladder tiers (pk 2026-12-04 'do that'): A = 2 independent sources, B = one official
# whitelisted source, C = verified reserve-bank fact. Logged per topic so a post (or a death)
# always names the tier that carried it.
def _tier(f):
 try:
  from fact_rules import single_official
 except ImportError:
  sys.path.insert(0,str(ROOT/'validator'));from fact_rules import single_official
 t='B' if any(single_official(c.get('sources',[])) for c in f.get('claims',[])) else 'A'
 return t+('-C' if f.get('id') in _reserve_ids else '')
from bounded_repair import StageRejected
import bounded_repair,shutil
result=[];selected=None;model_topics=0
log.extend(skipped_facts)
for topic_index,(score,fid) in enumerate(ranked,1):
 if fid not in admitted_ids:continue
 # A failed source fetch (403/500/timeout/DNS) must not kill the run: record C02 and try
 # the next ranked fact, the same as any other clean evidence-gate failure.
 try:
  report=check(facts[fid])
 except Exception as exc:
  report={'ok':False,'reasons':['source fetch failed: '+type(exc).__name__+': '+str(exc)[:180]],'semantic_status':'fetch-error'}
  source_blocked.record_fetch_failure(history,fid)
  _save_history()
 else:
  source_blocked.clear(history,fid)
  _save_history()
 log.append({'topic':fid,'tier':_tier(facts[fid]),**report})
 (out/'topic_attempts.json').write_text(json.dumps(log,indent=2))
 if not report['ok']:
  failure_log.record(out,fid,'evidence','C02','; '.join(str(r.get('reason',r)) if isinstance(r,dict) else str(r) for r in report['reasons']) or 'pre-model gate failed')
  continue
 if bounded_repair.CALLS>=bounded_repair.MAX_TOTAL_CALLS:
  log.append({'topic':fid,'status':'cooldown','reasons':['run text-generation budget already spent by earlier topics; skipped without spending calls']})
  result.append({'topic':fid,'status':'cooldown','reason':'run budget spent by earlier topics'})
  (out/'topic_attempts.json').write_text(json.dumps(log,indent=2))
  continue
 bounded_repair.begin_topic()
 model_topics+=1
 attempt=out/('attempt-'+str(topic_index)+'-'+fid);attempt.mkdir(exist_ok=True)
 # main 2026-12-11: pk must be able to see whether the reel is evergreen science or stale news, so the picked
 # fact's sources and their dates go in the run log rather than being hidden behind the ranking.
 _srcs=[src for c in facts[fid].get('claims',[]) for src in (c.get('sources') or [])]+list(facts[fid].get('sources') or [])
 _hosts=sorted({str(src.get('url','')).split('/')[2] if '://' in str(src.get('url','')) else str(src.get('org','')) for src in _srcs})
 _dates=sorted({str(src.get('date') or src.get('published') or '') for src in _srcs} - {''})
 print('TOPIC_PICK=%s pack=%s sources=%s dates=%s' % (fid, fid in _rich, ','.join(_hosts)[:200],
       ','.join(_dates) if _dates else 'none recorded'), flush=True)
 # 2026-12-11 (pk via main): show the story and the six lines before any TTS money is spent.
 # Same picker, same evidence gate, same writer, same Nepali stage; only the voice and the render stop.
 _SCRIPT_ONLY = os.environ.get('KB_SCRIPT_ONLY') == '1'
 _pack=os.environ.get('KB_NEWS_PACK') or ''
 _path=os.environ.get('KB_NEWS_PATH') or 'reserve'
 # 2026-12-12: a news story arrives as its own pack and is judged on the news path. Empty KB_NEWS_PACK keeps
 # the reserve path exactly as it was.
 sys.argv=['brain.py',str(attempt),'--fact',fid,'--lang','en','--min-seconds','30','--post-lang',_post_lang]+(['--no-voice'] if _SCRIPT_ONLY else [])+(['--pack',_pack,'--path',_path] if _pack else [])
 try:
  runpy.run_path(str(ROOT/'scripts/brain.py'),run_name='__main__')
 except StageRejected as exc:
  import llm
  llm.save_log(attempt/'llm_log.json')
  status='cooldown' if str(exc).startswith('Topic') else 'output-rejected'
  result.append({'topic':fid,'status':status,'reason':str(exc)[:400]})
  failure_log.record(out,fid,'write','M01',str(exc))
  (out/'recovery-summary.json').write_text(json.dumps(result,indent=2))
  continue
 except SystemExit as exc:
  if exc.code in (0,None):
   if _SCRIPT_ONLY:
    # main, 2026-12-11: a script-only run must clear every gate a full build clears before the voice. This path
    # used to exit here, above the content-drift gate, so run 48691787662 wrote and voiced seven good lines and
    # only then died on "script never addresses topic words". Same gates, same evidence, run before the money.
    # The pre-voice gates run inside brain.py now (GLM R1), so both a script-only run and a full build hit
    # them in the same place; this branch only reports what brain.py recorded.
    try:
     _pv=json.loads((attempt/'prevoice-gates.json').read_text())
    except Exception:
     _pv={'ok':False,'problems':['prevoice-gates.json missing: the pre-voice stage did not run'],'advisory':[]}
    if not _pv.get('ok'):
     result.append({'topic':fid,'status':'prevoice-gate','reason':'; '.join(_pv.get('problems') or ['pre-voice stage did not run'])[:400]})
     failure_log.record(out,fid,'write','P01','; '.join(_pv.get('problems') or []))
     (out/'recovery-summary.json').write_text(json.dumps(result,indent=2))
     print('PREVOICE_GATE_FAILED topic='+fid+' :: '+'; '.join(_pv.get('problems') or [])[:300],flush=True)
     continue
    _advisory=_pv.get('advisory') or []
    (out/'script-only.json').write_text(json.dumps({'ok':True,'fact':fid,'attempt':attempt.name,'prevoice_gates':'clean','advisory':_advisory,
      'note':'script-only run: the story and its lines are written, no voice, no render'},indent=2))
    (out/'recovery-summary.json').write_text(json.dumps(result+[{'topic':fid,'status':'script-only','attempt':attempt.name}],indent=2))
    print('SCRIPT_ONLY_DONE topic='+fid,flush=True)
    raise SystemExit(0)
   raise
  result.append({'topic':fid,'status':'stage-exit','reason':str(exc)[:400]})
  failure_log.record(out,fid,'write','M02',str(exc))
  (out/'recovery-summary.json').write_text(json.dumps(result,indent=2))
  continue
 except Exception as exc:
  msg=str(exc)
  if '429' in msg or 'free-tier limit' in msg or 'key' in msg.lower() and 'not set' in msg:
   blocked=quota_state.blocked_summary()
   (out/'blocked.json').write_text(json.dumps({'status':'blocked_by_quota','providers':blocked,'last_error':msg[:400]},indent=2))
   failure_log.record(out,fid,'models','Q01',msg,outcome='blocked_by_quota')
   raise SystemExit('blocked_by_quota: '+('; '.join(blocked) if blocked else msg)+'. Free limits reached; not retrying, no story can proceed until reset.')
  result.append({'topic':fid,'status':'crash','reason':repr(exc)[:400]})
  failure_log.record(out,fid,'crash','X00',repr(exc))
  (out/'recovery-summary.json').write_text(json.dumps(result,indent=2))
  continue
 import content_drift
 try:
  drift=content_drift.run(attempt)
 except Exception as exc:
  drift=['drift check could not run: '+repr(exc)]
 if drift and facts[fid].get('category')=='space':
  # pk 2026-11-27 ("Don't check", space niche only): drift no longer blocks a space story. It is recorded and must be told to pk with the video.
  (attempt/'drift-warning.json').write_text(json.dumps({'ok':False,'blocking':False,'note':'Space niche: content-drift check is a warning, not a block (pk 2026-11-27). Words below are not in the cited NASA quote.','problems':drift},indent=2))
  drift=[]
 if drift:
  result.append({'topic':fid,'status':'content-drift','reason':'; '.join(drift)[:400]})
  failure_log.record(out,fid,'write','D01','; '.join(drift))
  (out/'recovery-summary.json').write_text(json.dumps(result,indent=2))
  continue
 selected=fid
 for item in attempt.iterdir():
  if item.is_file():shutil.copy2(item,out/item.name)
 break
(out/'selection.json').write_text(json.dumps(dict(selected=selected,ranking=ranked,excluded=sorted(excluded),pack_audit_skipped=[s['topic'] for s in skipped_facts],model_topics_tried=model_topics,method='never-stop: every admitted story, bounded repair per stage, failures logged as signatures'),indent=2))
if (out/'failure-log.json').exists():
 queue=failure_log.merge_queue(out/'failure-log.json')
 (out/'grow-queue.json').write_text(json.dumps(queue,indent=2))
if not selected:raise SystemExit('No admitted story produced a video this run ('+str(len(log))+' attempts). See failure-log.json, recovery-summary.json and grow-queue.json. Each failure signature is queued for a grow fix.')
