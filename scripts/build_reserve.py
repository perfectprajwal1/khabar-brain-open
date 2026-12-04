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


def refill(outdir, target=30, rounds=5, maxn=6, discover=None, today=None):
    discover = discover or discover_facts.discover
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
                f['reserve_since'] = today.strftime('%Y-%m-%d')
                f['expires'] = (today + datetime.timedelta(days=30)).strftime('%Y-%m-%d')  # Tier C: evergreen bank entries expire (pk 2026-12-04)
                reserve['facts'].append(f)
                added.append(f['id'])
                known_ids.add(f['id'])
                known_topics.append(f.get('topic', ''))
    reserve['note'] = ('Verified ahead of time by the same discovery gates as a hand-written pack fact '
                       '(shape, extraction, offline audit, live evidence, writable). Merged into the pack '
                       'by autonomous_top at run start; consumption is recorded in used_history.')
    RESERVE.write_text(json.dumps(reserve, indent=1, ensure_ascii=False))
    print('reserve: kept %d (dropped %d used/blocked), added %d -> %d total: %s'
          % (before - dropped, dropped, len(added), len(reserve['facts']), ', '.join(added) or '-'))
    return added


if __name__ == '__main__':
    outdir = Path(sys.argv[sys.argv.index('--out') + 1]) if '--out' in sys.argv else Path('reserve-run')
    target = int(sys.argv[sys.argv.index('--target') + 1]) if '--target' in sys.argv else 30
    rounds = int(sys.argv[sys.argv.index('--rounds') + 1]) if '--rounds' in sys.argv else 5
    refill(outdir, target=target, rounds=rounds)
