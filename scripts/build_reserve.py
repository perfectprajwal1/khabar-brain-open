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


def _fetch_ok(fetch_pages, fact):
    """The pages that fetched as real text, retried once (a transient 429 must not read as a dead source).

    publisher travels with the page because fetched_quote_bank keys its quotes by it."""
    ok = []
    for _ in range(2):
        pgs = fetch_pages(fact)
        items = pgs.items() if isinstance(pgs, dict) else ((p.get('url'), p) for p in pgs)
        pages = [{'url': u, 'status': (p or {}).get('status', ''), 'text': (p or {}).get('text', ''),
                  'publisher': (p or {}).get('publisher') or (p or {}).get('org') or ''} for u, p in items]
        ok = [pg for pg in pages if pg['status'] == 'ok' and pg['text']]
        if len(ok) >= 2:
            break
    return ok


def span_ledger(fact, fetch_pages=None):
    """The ledger this fact's own sources support, built the way the write stage builds it.

    Same order and same validators as write_stage_errors: quote_first first (its claims are picked
    sentences, so cross-source backing is settled by quotes_disagree at build time), then
    claim_from_quote (a verbatim span two sources share). Returns (ledger, note) or (None, reason).

    2026-12-11 (main, pk's rule 'the material has to change, not the gate'): 12 of 26 banked reserve facts
    and 7 of 33 pack facts already have a valid two-source ledger available, yet the write stage fails them
    because it checks the fact's own model-written claims instead of this ledger. Building it here is what
    lets the banked fact carry claims its sources actually state.
    """
    import discover_facts, quote_first, fetched_quote_bank
    from two_step_script import validate_ledger
    from claim_from_quote import build_ledger as cfq_build
    fetch_pages = fetch_pages or discover_facts.fetch_pages
    ok = _fetch_ok(fetch_pages, fact)
    if len(ok) < 2:
        return None, 'fewer than 2 fetchable sources (%d)' % len(ok)
    det, note = quote_first.build_ledger(fact, ok)
    if det is not None:
        errs = quote_first.validate_ledger(det, ok)
        if not errs:
            return det, 'quote-first: %d claims' % len(det.get('claims') or [])
    led = cfq_build(fact, ok, extra_quotes=fetched_quote_bank.quote_bank(ok).values())
    if led and len(led.get('claims') or []) >= 2:
        errs = validate_ledger(led, ok, paraphrase=True)
        if not errs:
            return led, 'claim-from-quote: %d claims' % len(led['claims'])
    return None, 'no ledger its sources support (%s)' % (note or 'no shared span')


def span_first_fact(fact, fetch_pages=None):
    """The fact rewritten so its claims ARE the spans its sources share, or (None, reason).

    Every claim is re-checked with claim_repair.ledger_errors, the per-claim half of the ledger's own bar
    (fact rules per source plus the controlled-paraphrase support check). quote_first.validate_ledger passed
    cornea-receives-oxygen-from-air while one of its three claims still failed a negation mismatch, so a built
    ledger is not by itself proof that the claims ship. Failing claims are dropped, and fewer than two
    survivors means the fact is declined rather than banked with a claim the gate will refuse.

    The discovery topic stays as the proposed topic; the told topic is derived from the verified claims
    (topic_from_claims.derive_topic), which is what the write stage does anyway.
    """
    import topic_from_claims
    from claim_repair import ledger_errors
    led, note = span_ledger(fact, fetch_pages=fetch_pages)
    if not led:
        return None, note
    built = [{'text': c['text'], 'sources': c['sources']} for c in led.get('claims') or []]
    claims = [c for c in built if not ledger_errors(c, fact.get('topic', ''))]
    if len(claims) < 2:
        return None, 'only %d of %d built claims pass the claim gate' % (len(claims), len(built))
    derived = topic_from_claims.derive_topic(fact.get('topic', ''), claims)
    if not derived:
        return None, 'the verified claims share no content word with the discovery topic'
    out = dict(fact)
    out['topic_proposed'] = fact.get('topic', '')
    out['topic'] = derived
    out['claim'] = claims[0]['text']
    out['claims'] = claims
    out['span_built'] = True
    out['span_note'] = note
    return out, note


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
    ok = _fetch_ok(fetch_pages, fact)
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


def refill(outdir, target=30, rounds=5, maxn=6, discover=None, today=None, write_check=None,
           span_first=False, span_build=None):
    discover = discover or discover_facts.discover
    write_check = write_check or write_stage_errors
    span_build = span_build or span_first_fact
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
    span_checks = []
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
                if span_first:
                    rewritten, why = span_build(f)
                    span_checks.append({'id': f.get('id'), 'ok': bool(rewritten), 'note': why})
                    if not rewritten:
                        # 2026-12-11: a fact whose own sources cannot support a two-source claim would be
                        # refused at the write stage, so it is not banked. This is generation changing its
                        # output, not the gate changing its bar.
                        continue
                    f = rewritten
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
    if span_checks:
        try:
            (Path(outdir) / 'reserve-span-checks.json').write_text(json.dumps(span_checks, indent=1))
        except Exception:
            pass
        print('span-first: %d of %d candidates banked with span-built claims (%s)'
              % (sum(1 for c in span_checks if c['ok']), len(span_checks),
                 '; '.join('%s: %s' % (c['id'], c['note']) for c in span_checks if not c['ok'])[:300] or '-'))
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
    span_first = '--span-first' in sys.argv
    maxn = int(sys.argv[sys.argv.index('--maxn') + 1]) if '--maxn' in sys.argv else 6
    refill(outdir, target=target, rounds=rounds, span_first=span_first, maxn=maxn)
