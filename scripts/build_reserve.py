"""Reserve pack (pk 2026-12-04 'tell what is failing... so it never fails', pick 1 via main):
verified stories ahead of time.

Runs the same discovery as the daily chain (model proposes, live sources decide: shape,
extraction, offline audit, live evidence, writable - every gate unchanged) in a loop until the
reserve holds --target facts, so the daily run can draw verified stories instead of relying on
same-day luck. Refill first drops facts the daily chain already used or blocked
(used_history), so nothing is told twice. autonomous_top.py merges the reserve into the pack
at run start (runner-local; consumption is recorded in used_history by the existing flow).
"""
import sys, json, datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import discover_facts

RESERVE = ROOT / 'assets/facts/reserve.json'
PACK = ROOT / 'assets/facts/fact_pack.json'
HIST = ROOT / 'assets/facts/used_history.json'


def _load(p, default):
    return json.loads(p.read_text()) if p.exists() else default


def fresh(fact, known_ids, known_topics):
    """Same dedupe spirit as shape_problems: new id, and topic+claim shares <2 content
    words with every known topic."""
    if fact.get('id') in known_ids:
        return False
    words = discover_facts.topic_words((fact.get('topic') or '') + ' ' + (fact.get('claim') or ''))
    for t in known_topics:
        if len(words & discover_facts.topic_words(t)) >= 2:
            return False
    return True


def _expired(f, today):
    exp = f.get('expires')
    if not exp:
        return False  # entries from before expiry existed stay; refill re-stamps on next add
    try:
        return datetime.date.fromisoformat(exp) < today
    except ValueError:
        return True


def write_stage_errors(fact, fetch_pages=None):
    """Production write-stage evidence checks, run at refill admission (main 2026-12-05):
    the 4:15 AM chain dry-fired both banked facts - mantis-shrimp dropped by quote-first
    (sources disagree) and earth-core rejected by the ledger's duplicate-claim check.
    Both checks are deterministic, so the refill runs them BEFORE banking: quote-first's
    disagreement drop, then whichever deterministic ledger builds (quote-first, else
    claim-from-quote) through the same validate_ledger the write stage uses. When neither
    deterministic path builds a ledger, the model evidence stage stays a write-time
    decision and the fact banks as before. No gate loosened - the write stage's own
    functions, run earlier. fetch_pages is injectable for offline tests."""
    import discover_facts, quote_first
    from two_step_script import validate_ledger
    fetch_pages = fetch_pages or discover_facts.fetch_pages
    # GLM audit 2026-12-09 (pk via main): a transient fetch failure (429, geo-block, flake)
    # read as "source dead" and killed good facts silently (the venus failure mode). Retry the
    # fetch ONCE before judging; a genuinely dead source still rejects after the retry.
    ok = []
    for _ in range(2):
        pgs = fetch_pages(fact)
        items = pgs.items() if isinstance(pgs, dict) else ((p.get('url'), p) for p in pgs)
        pages = [{'url': u, 'status': (p or {}).get('status', ''), 'text': (p or {}).get('text', '')} for u, p in items]
        ok = [pg for pg in pages if pg['status'] == 'ok' and pg['text']]
        if len(ok) >= 2:
            break
    if len(ok) < 2:
        return ['write-stage admission: fewer than 2 fetchable sources']
    det, qfn = quote_first.build_ledger(fact, ok)
    if det is None and qfn == 'disagree':
        return ['quote-first: the two sources picked sentences disagree on numbers, dates or negation']
    if det is not None:
        errs = quote_first.validate_ledger(det, ok)
        if errs:
            return errs
        return _topic_derivation_errors(fact, det)
    from claim_from_quote import build_ledger as cfq_build
    det = cfq_build(fact, ok)
    if det is None:
        return []   # no deterministic ledger: the model evidence stage decides at write time
    errs = validate_ledger(det, ok, paraphrase=True)   # discovered facts use controlled paraphrase (brain.py _PARA)
    if errs:
        return errs
    return _topic_derivation_errors(fact, det)


def _topic_derivation_errors(fact, ledger):
    """pk 2026-12-05 'yes 1': the write stage derives the reel topic from the ledger's
    verified claims (topic_from_claims.derive_topic). Admission runs the same derivation
    so a fact whose verified claims share no content word with its discovery topic - the
    reel would promise one thing and prove another - is never banked. A fact that passes
    here derives a quote-supported topic at write time by construction."""
    import topic_from_claims
    if not topic_from_claims.derive_topic(fact.get('topic', ''), ledger.get('claims', [])):
        return ['write-stage admission: the verified claims share no content word with the discovery topic %r; the reel would promise one thing and prove another' % fact.get('topic', '')]
    return []


def refill(outdir, target=30, rounds=5, maxn=6, discover=None, today=None, write_check=None):
    discover = discover or discover_facts.discover
    write_check = write_check or write_stage_errors
    today = today or datetime.datetime.utcnow().date()
    pack = _load(PACK, {'facts': []})
    hist = _load(HIST, {})
    reserve = _load(RESERVE, {'facts': []})
    used_ids = set(hist.get('completed_preview_topics', []))
    import blocked_topics
    blocked = [t.replace('-', ' ') for t in blocked_topics.active_blocked(hist)]
    before = len(reserve['facts'])
    reserve['facts'] = [f for f in reserve['facts']
                        if f.get('id') not in used_ids
                        and not _expired(f, today)
                        and not any(len(discover_facts.topic_words(f.get('topic', '')) & discover_facts.topic_words(b)) >= 2 for b in blocked)]
    dropped = before - len(reserve['facts'])
    known_ids = {f['id'] for f in pack['facts']} | {f['id'] for f in reserve['facts']} | used_ids
    known_topics = ([f.get('topic', '') for f in pack['facts']]
                    + [f.get('topic', '') for f in reserve['facts']] + blocked)
    added = []
    write_checks = []
    for _ in range(rounds):
        if len(reserve['facts']) >= target:
            break
        try:
            new = discover(outdir, maxn=maxn, apply=False)
        except (SystemExit, Exception) as e:   # pk 2026-12-04 GLM audit: a provider Stop in round N used to throw away facts accepted in rounds 1..N-1
            print('refill: round stopped (%s: %s); keeping the %d facts already accepted' % (type(e).__name__, str(e)[:160], len(added)))
            break
        for f in new or []:
            if len(reserve['facts']) >= target:
                break
            if fresh(f, known_ids, known_topics):
                wse = write_check(f)
                write_checks.append({'id': f.get('id'), 'ok': not wse, 'errors': wse[:3]})
                if wse:
                    continue   # would die at the write stage's own checks; do not bank it
                f['reserve_since'] = today.strftime('%Y-%m-%d')
                f['expires'] = (today + datetime.timedelta(days=90)).strftime('%Y-%m-%d')  # Tier C: evergreen bank entries expire (pk 2026-12-04: 30 days; GLM audit 2026-12-05: 90 so a healthy banked fact is not silently pruned while fixes land)
                reserve['facts'].append(f)
                added.append(f['id'])
                known_ids.add(f['id'])
                known_topics.append(f.get('topic', ''))
    reserve['note'] = ('Verified ahead of time by the same discovery gates as a hand-written pack fact '
                       '(shape, extraction, offline audit, live evidence, writable) plus the production '
                       'write-stage checks at admission (quote-first disagreement, ledger validation). '
                       'Merged into the pack by autonomous_top at run start; consumption is recorded in used_history.')
    try:
        (Path(outdir) / 'reserve-write-checks.json').write_text(json.dumps(write_checks, indent=1))
    except Exception:
        pass
    rejected = [c for c in write_checks if not c['ok']]
    print('write-stage admission: %d passed, %d rejected (%s)'
          % (len(write_checks) - len(rejected), len(rejected),
             '; '.join('%s: %s' % (c['id'], c['errors'][0][:80]) for c in rejected[:5]) or '-'))
    RESERVE.write_text(json.dumps(reserve, indent=1, ensure_ascii=False))
    print('reserve: kept %d (dropped %d used/blocked), added %d -> %d total: %s'
          % (before - dropped, dropped, len(added), len(reserve['facts']), ', '.join(added) or '-'))
    return added


if __name__ == '__main__':
    outdir = Path(sys.argv[sys.argv.index('--out') + 1]) if '--out' in sys.argv else Path('reserve-run')
    target = int(sys.argv[sys.argv.index('--target') + 1]) if '--target' in sys.argv else 30
    rounds = int(sys.argv[sys.argv.index('--rounds') + 1]) if '--rounds' in sys.argv else 5
    refill(outdir, target=target, rounds=rounds)
