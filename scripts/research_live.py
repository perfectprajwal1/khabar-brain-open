"""Auto-researcher, LIVE orchestrator (pk 2026-12-08 'System should run fully on its own').

Mines verified facts from YouTube-derived topics and banks them into assets/facts/reserve.json
through the SAME gates as the reserve refill (discover_facts.offline_problems, build_reserve.fresh,
build_reserve.write_stage_errors). No brain gate is touched and nothing is loosened: a fact that
would fail the refill fails here.

Run order (the workflow runs the key-requiring steps first, as separate steps):
  1. research_yt_pool.py      (YT_API_KEY)    -> research-out/pool.json        [once a day, ~5,400 units]
  2. research_map_topics.py   (NVIDIA_API_KEY)-> research-out/pool_topics.json
  3. THIS SCRIPT              (NVIDIA_API_KEY for scoring; rest is keyless)
     a. topics: pool_topics.json when present, else Wikipedia category lanes (research_signals)
     b. mine exact page sentences per topic (Wikipedia reference links, major/official only)
     c. model-score for reel quality; UNSCORED CARDS ARE NEVER BANKED (no scorer, no new facts)
     d. assemble 2-source tier-A entries (two distinct major/official pages, numbers must agree)
     e. bank pk-approved staged entries (assets/research/staged_entries.json) and assembled
        entries that pass every gate, stamping reserve_since/expires like the refill
Output: research-run/report.json (funnel + banked ids + reject reasons).

Every network/model step is injectable for offline tests. Free only: Wikipedia + YouTube Data API
free quota + the same free text providers as discovery.
"""
import sys, os, json, re, time, signal, datetime, collections, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'validator'))

import discover_facts as df
import build_reserve as br
import research_verify as rv
import research_cards as rc
import research_wow as rw
import research_signals as rs
import topic_gate

STAGED = ROOT / 'assets' / 'research' / 'staged_entries.json'
OUT = ROOT / 'research-out'
RESERVE_TARGET = 30          # same target as the refill: never bank past a full reserve
PER_TOPIC = 4                # max sentences kept per topic
TOPIC_TIMEOUT = 40           # seconds; one slow topic never stalls the run
MAX_BANK = 5                 # a single run never floods the pool


# ---------- sentence mining (research_onesrc.py logic, importable) ----------

class _Timeout(Exception):
    pass


def _alarm(*_):
    raise _Timeout()


def mine_topic(title, lane, fetch=None, extlinks=None, pause=0.3, per_topic=PER_TOPIC):
    """Exact sentences with a number, naming the topic, from the article's major/official
    reference pages. fetch(url)->text and extlinks(title)->[urls] injectable."""
    fetch = fetch or df.fetch
    extlinks = extlinks or (lambda t: df.wiki_extlinks(t, domains=None, limit=40))
    got = []
    links = [u for u in extlinks(title) if rc.source_tier(u) == 'major'][:6]
    for u in links:
        time.sleep(pause)
        try:
            txt = fetch(u)
        except Exception:
            continue
        for s in rv.sentences(txt):
            if (re.search(r'\d', s) and rv.anchored(title, s)
                    and rc.true_weird_ok(s, s, u, list(rv.subject_words(title)))[0]
                    and len(got) < per_topic and not any(s == g['s'] for g in got)):
                got.append({'s': s, 'u': u})
    return {'lane': lane, 'found': got}


def mine_all(topics, fetch=None, extlinks=None, pause=0.3, per_topic=PER_TOPIC,
             topic_timeout=TOPIC_TIMEOUT):
    """topics: [(title, lane)]. One slow or failing topic costs that topic only."""
    out = {}
    signal.signal(signal.SIGALRM, _alarm)
    for title, lane in topics:
        signal.alarm(topic_timeout)
        try:
            out[title] = mine_topic(title, lane, fetch=fetch, extlinks=extlinks,
                                    pause=pause, per_topic=per_topic)
        except BaseException as e:
            out[title] = {'lane': lane, 'found': [{'err': type(e).__name__}]}
        finally:
            signal.alarm(0)
    return out


# ---------- scoring ----------

def score_sentences(mined, llm, min_score=7):
    """Model-scored cards, wow >= min_score. A failing scorer yields NOTHING (never admit
    unscored sentences - the quality bar is part of the approved method)."""
    cards = []
    for title, v in mined.items():
        for g in v['found']:
            if 's' in g:
                cards.append(rc.make_true_card(title, g['s'], g['s'], g['u'], v['lane']))
    scored = []
    for i in range(0, len(cards), 25):
        scored += rw.score_cards(cards[i:i + 25], llm, min_score=min_score)
    return scored


# ---------- 2-source entry assembly ----------

def _nums(text):
    """Normalized number tokens (commas stripped, trailing dots dropped)."""
    return [n.rstrip('.').replace(',', '') for n in re.findall(r'\d[\d,.]*', text)]


def pair_cards(scored):
    """Group scored cards by topic; pair the best card with a supporting card from a DIFFERENT
    source whose sentence carries every number of the primary claim. Returns [(primary, second)]."""
    by_topic = collections.defaultdict(list)
    for c in scored:
        by_topic[c['topic']].append(c)
    pairs = []
    for topic, cs in by_topic.items():
        cs.sort(key=lambda c: -c.get('wow', 0))
        for primary in cs:
            pnums = _nums(primary['claim'])
            if not pnums:
                continue
            for other in cs:
                if other is primary or other['source_org'] == primary['source_org']:
                    continue
                if all(n in _nums(other['quote']) for n in pnums):
                    pairs.append((primary, other))
                    break
            else:
                continue
            break      # one entry per topic per run
    return pairs


def assemble_entry(primary, second):
    """Reserve-format tier-A entry, same shape as the researcher's staged entries."""
    srcs = [{'org': primary['source_org'], 'url': primary['source_url'], 'quotes': [primary['quote']]},
            {'org': second['source_org'], 'url': second['source_url'], 'quotes': [second['quote']]}]
    return {'id': rv.slug(primary['topic'] + '-' + (_nums(primary['claim']) or ['fact'])[0]),
            'topic': primary['topic'],
            'claim': primary['claim'],
            'category': primary.get('lane', ''),
            'wiki_title': primary['topic'],
            'sources': srcs,
            'claims': [{'id': 'c1', 'text': primary['claim'], 'sources': srcs}],
            'do_not_state': [],
            'tier': 'A',
            'discovered': True,
            'origin': 'researcher-youtube'}


# ---------- banking through the refill's own gates ----------

def reel_proof_errors(cand):
    """pk 2026-12-08 (researcher confirmed): banking must reject a fact whose quote pair
    cannot state the full claim - the write stage's own per-quote controlled paraphrase rule
    (strict_evidence.full_quote_support_paraphrase: every claim token, in order, in EACH
    quote) plus number-set equality (claim_disagreement.disagreements), run offline at
    admission on the entry's own quotes so a banked fact is reel-proof by construction.
    Researcher's pairing method: assets/research/OVERLAP_METHOD.md + scripts/researcher_overlap.py.
    Evidence: run 48026646586 (snailfish) died at write M02 on exactly this gap; m87,
    solar-system and mars were confirmed unfixable this way and retired."""
    from strict_evidence import full_quote_support_paraphrase
    from claim_disagreement import disagreements
    errs = []
    for c in cand.get('claims', []):
        quotes = [q for s in c.get('sources', [])
                  for q in (s.get('quotes') or ([s['quote']] if s.get('quote') else []))]
        errs += full_quote_support_paraphrase(c.get('text', ''), quotes)
    errs += [d.get('reason', str(d)) for d in disagreements(cand.get('claims', []))]
    return errs


def bank(outdir, candidates, max_bank=MAX_BANK, target=RESERVE_TARGET, today=None,
         write_check=None, live_check=None, reel_check=None, reserve_path=None, pack_path=None, hist_path=None):
    """Run every candidate through offline_problems + fresh + write_stage_errors (the refill's
    exact admission path) + the reel-proof quote-pair check (reel_proof_errors) + the LIVE
    evidence pre-model check (topic_gate.check_candidate:
    number-set agreement, owner-group diversity, quote length, wording distinctness, live
    fetches). pk 2026-12-08: all 4 hand-staged facts passed banking but died at the live
    evidence stage, so banking now runs the live rules too - same checks earlier, nothing
    loosened. Returns (banked_ids, report_rows). Writes reserve.json ONLY when something
    was banked."""
    write_check = write_check or br.write_stage_errors
    reel_check = reel_check or reel_proof_errors
    live_check = live_check or (lambda c: topic_gate.check_candidate(c, df.fetch))
    today = today or datetime.datetime.utcnow().date()
    reserve_path = reserve_path or br.RESERVE
    pack = br._load(pack_path or br.PACK, {'facts': []})
    hist = br._load(hist_path or br.HIST, {})
    reserve = br._load(reserve_path, {'facts': []})
    used = set(hist.get('completed_preview_topics', []))
    known_ids = {f['id'] for f in pack['facts']} | {f['id'] for f in reserve['facts']} | used
    known_topics = [f.get('topic', '') for f in pack['facts'] + reserve['facts']]
    room = max(0, target - len(reserve['facts']))
    banked, rows = [], []
    for cand in candidates:
        row = {'id': cand.get('id'), 'topic': cand.get('topic')}
        if len(banked) >= max_bank or len(banked) >= room:
            row['rejected'] = 'reserve full or run cap reached'
        else:
            problems = df.offline_problems(cand, known_ids, known_topics)
            if problems:
                row['rejected'] = 'offline gate: ' + problems[0][:120]
            elif not br.fresh(cand, known_ids, known_topics):
                row['rejected'] = 'duplicate of known topic'
            else:
                wse = write_check(cand)
                if wse:
                    row['rejected'] = 'write stage: ' + wse[0][:120]
                    rows.append(row)
                    continue
                rpe = reel_check(cand)
                if rpe:
                    row['rejected'] = 'reel-proof: ' + rpe[0][:120]
                    rows.append(row)
                    continue
                try:
                    live = live_check(cand)
                except topic_gate.TopicLimitStop as e:
                    row['rejected'] = 'live evidence: source limit, stop banking new facts this run: ' + str(e)[:100]
                    rows.append(row)
                    break        # a provider/source limit stops this run's banking, never retries in a loop
                except Exception as e:
                    row['rejected'] = 'live evidence error: ' + type(e).__name__
                    rows.append(row)
                    continue
                if not live.get('ok'):
                    row['rejected'] = 'live evidence: ' + '; '.join(
                        str(r.get('reason', r)) if isinstance(r, dict) else str(r)
                        for r in live.get('reasons', []))[:150]
                else:
                    cand['reserve_since'] = today.strftime('%Y-%m-%d')
                    cand['expires'] = (today + datetime.timedelta(days=90)).strftime('%Y-%m-%d')
                    reserve['facts'].append(cand)
                    banked.append(cand['id'])
                    known_ids.add(cand['id'])
                    known_topics.append(cand.get('topic', ''))
                    row['banked'] = True
        rows.append(row)
    if banked:
        Path(reserve_path).write_text(json.dumps(reserve, indent=1, ensure_ascii=False))
    return banked, rows


# ---------- orchestration ----------

def run(outdir, max_topics=80, max_bank=MAX_BANK, today=None, llm=None, fetch=None,
        extlinks=None, write_check=None, live_check=None, reel_check=None, pick_titles=None,
        mined=None, scored=None, reserve_path=None, pack_path=None, hist_path=None,
        staged_path=None, pause=0.3):
    outdir = Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    funnel = collections.Counter(); report = {'date': str(today or datetime.datetime.utcnow().date())}
    candidates = []

    # 1. pk-approved staged entries first (they re-pass every gate here; fresh() dedupes them away later)
    staged_path = staged_path or STAGED
    staged = json.loads(Path(staged_path).read_text()) if Path(staged_path).exists() else []
    funnel['staged'] = len(staged)
    candidates += [dict(e) for e in staged]

    # 2. topics: YouTube pool when mapped, else Wikipedia category lanes (keyless fallback)
    topics = None
    pt = OUT / 'pool_topics.json'
    if pt.exists():
        topics = [(t, v.get('lane', '')) for t, v in json.loads(pt.read_text()).items()][:max_topics]
        report['topic_source'] = 'youtube-pool'
    else:
        pick = pick_titles or rs.pick_titles
        pack = br._load(pack_path or br.PACK, {'facts': []})
        reserve = br._load(reserve_path or br.RESERVE, {'facts': []})
        known = [f.get('topic', '') for f in pack['facts'] + reserve['facts']]
        topics = [(p['title'], p['lane']) for p in pick(n=max_topics, known_topics=known)]
        report['topic_source'] = 'wikipedia-lanes-fallback'
    funnel['topics'] = len(topics)

    # 3. mine -> score -> assemble (all skippable via injection in tests)
    mined = mined if mined is not None else mine_all(topics, fetch=fetch, extlinks=extlinks, pause=pause)
    funnel['sentences'] = sum(len([g for g in v['found'] if 's' in g]) for v in mined.values())
    if scored is not None:
        pass
    elif llm is not None:
        scored = score_sentences(mined, llm)
    else:
        scored = []
        report['scoring'] = 'no scorer available: no new facts banked from mining (staged entries unaffected)'
    funnel['scored_7plus'] = len(scored)
    pairs = pair_cards(scored)
    funnel['two_source_pairs'] = len(pairs)
    candidates += [assemble_entry(p, s) for p, s in pairs]

    # 4. bank through the refill's gates
    banked, rows = bank(outdir, candidates, max_bank=max_bank, today=today,
                        write_check=write_check, live_check=live_check, reel_check=reel_check,
                        reserve_path=reserve_path, pack_path=pack_path, hist_path=hist_path)
    report['funnel'] = dict(funnel)
    report['banked'] = banked
    report['rejected'] = [r for r in rows if r.get('rejected')]
    (outdir / 'report.json').write_text(json.dumps(report, indent=1, ensure_ascii=False))
    print(json.dumps(report, indent=1, ensure_ascii=False))
    return report


if __name__ == '__main__':
    a = sys.argv
    g = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    llm = None
    if os.environ.get('NVIDIA_API_KEY'):
        from research_llm import llm as _llm
        llm = _llm
    run(g('--out', 'research-run'), max_topics=int(g('--max-topics', 80)), llm=llm)
