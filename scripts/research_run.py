"""Daily researcher orchestrator. DRY RUN by default: never writes assets/facts/reserve.json,
never posts, never touches brain gates. Output goes to --out (artifact):
  candidates.json  every titled candidate + reject reason
  admitted.json    facts that passed shape + offline audit + write-stage admission
  funnel.json      proposed / fetched / quoted / passed / admitted + top reject reasons
Usage: python scripts/research_run.py --out research-run [--n 40] [--no-rank]
Funnel-first: no yield target is set here; the funnel (per lane, per reject reason, per fetch-failure cause) decides it.
"""
import sys, json, collections, datetime, traceback
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
import research_signals as rs
import research_verify as rv
import discover_facts as df
import build_reserve as br

ROOT = Path(__file__).resolve().parent.parent


def live_month(today=None):
    """DYK archive path for the CURRENT month ('2026/December'); research_dyk.fetch_hooks'
    own default is a stale hardcoded month (GLM audit 2026-12-09: verify the caller passes
    a live month before wiring)."""
    d = today or datetime.datetime.utcnow().date()
    return '%d/%s' % (d.year, d.strftime('%B'))


def run(outdir, n=40, niche=None, rank=True, picks=None, build=None, write_check=None, today=None,
        dyk=False, dyk_month=None, dyk_limit=15, dyk_hooks=None):
    outdir = Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    build = build or rv.build_candidate
    write_check = write_check or br.write_stage_errors
    pack = br._load(br.PACK, {'facts': []})
    hist = br._load(br.HIST, {})
    reserve = br._load(br.RESERVE, {'facts': []})
    used = set(hist.get('completed_preview_topics', []))
    known_ids = {f['id'] for f in pack['facts']} | {f['id'] for f in reserve['facts']} | used
    known_topics = [f.get('topic', '') for f in pack['facts'] + reserve['facts']]
    rv.STATS.clear()
    picks = picks if picks is not None else rs.pick_titles(n=n, niche_pick=None, known_topics=known_topics, rank=rank)  # niche layer is logging-only: zero weight influence
    funnel = collections.Counter(); rejects = collections.Counter(); log = []; admitted = []
    if dyk:
        # E2 (GLM audit 2026-12-09, pk 'follow everything glm last reply'): wire the written-but-
        # never-called DYK stream in. Wikipedia:Did_you_know_archive/<live month> is a daily-fresh
        # stream of pre-vetted weird facts; hook titles join the picks and face the SAME two-source
        # build_candidate pipeline and every gate. Dry-run safe; fetch injectable for tests.
        import research_dyk as rdk
        month = dyk_month or live_month(today)
        try:
            hooks = dyk_hooks if dyk_hooks is not None else rdk.fetch_hooks(month)
        except Exception as e:
            rv.STATS[rv.classify(e)] += 1
            hooks = []
        seen = {p['title'].lower() for p in picks}
        hook_picks = [{'title': h['title'], 'lane': 'weird', 'views': 0, 'dyk': True}
                      for h in hooks if rdk.hook_ok(h) and h['title'].lower() not in seen][:dyk_limit]
        funnel['dyk_hooks'] = len(hooks)
        funnel['dyk_picks'] = len(hook_picks)
        picks = list(picks) + hook_picks
    funnel['proposed'] = len(picks)
    for p in picks:
        row = {'title': p['title'], 'lane': p['lane'], 'views30d': p.get('views', 0)}
        try:
            cand, why = build(p['title'], p['lane'])
            if cand is None:
                row['rejected'] = why
            else:
                funnel['quoted'] += 1
                problems = df.offline_problems(cand, known_ids, known_topics)
                if problems:
                    row['rejected'] = 'offline gate: ' + problems[0][:120]
                else:
                    funnel['passed_offline'] += 1
                    if not br.fresh(cand, known_ids, known_topics):
                        row['rejected'] = 'duplicate of known topic'
                    else:
                        wse = write_check(cand)
                        if wse:
                            row['rejected'] = 'write stage: ' + wse[0][:120]
                        else:
                            funnel['admitted'] += 1
                            row['admitted'] = cand['id']
                            admitted.append(cand); known_ids.add(cand['id']); known_topics.append(cand['topic'])
        except Exception as e:      # per-candidate isolation: one failure never stops the run
            row['rejected'] = 'error: %s' % type(e).__name__
            funnel['errors'] += 1
        if row.get('rejected'):
            rejects[row['rejected'].split(':')[0] if row['rejected'].startswith(('offline', 'write', 'error')) else row['rejected']] += 1
        log.append(row)
    funnel['fetched'] = funnel['proposed'] - rejects.get('wiki fetch failed', 0)  # the actual key research_verify returns (GLM audit 2026-12-09: the old 'wiki fetch failed: HTTPError' key never matched, so fetched was silently wrong)
    rep = {'fetch_and_reject_causes': dict(rv.STATS), 'date': (today or datetime.datetime.utcnow().date()).isoformat(), 'dry_run': True,
           'dyk_month': (dyk_month or live_month(today)) if dyk else None,
           'funnel': dict(funnel), 'top_reject_reasons': rejects.most_common(5),
           'lane_counts': dict(collections.Counter(p['lane'] for p in picks)),
           'admitted_by_lane': dict(collections.Counter(c['category'] for c in admitted))}
    (outdir / 'candidates.json').write_text(json.dumps(log, indent=1))
    (outdir / 'admitted.json').write_text(json.dumps({'facts': admitted}, indent=1, ensure_ascii=False))
    (outdir / 'funnel.json').write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))
    return rep


if __name__ == '__main__':
    a = sys.argv
    g = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    run(g('--out', 'research-run'), n=int(g('--n', 40)), niche=None, rank='--no-rank' not in a,
        dyk='--dyk' in a, dyk_month=g('--dyk-month'))
