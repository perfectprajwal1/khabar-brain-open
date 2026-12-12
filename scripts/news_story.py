"""Turn today's news pick into a fact-pack entry that brain.py can build a reel from.

One dispatch, unattended: poll the feeds, pick a story (Nepal first, two independent publishers, recency only
breaks a tie), fetch both bodies, build the ledger on the strict lane, and let the production gate judge it. The
story either clears or it is dropped with the gate's own words and the next one is taken.

Nothing here is wired into the posting path: it writes a pack file and prints the verdict. Wiring happens only
after a reel from this path passes every gate on its own (DECISION 2026-12-12, scripts/decisions.py).

Usage:
    python scripts/news_story.py --out assets/facts/news_pack.json [--tries 4]
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'validator'))

import news_claims as nc  # noqa: E402
import news_feed as nf  # noqa: E402
from two_step_script import validate_ledger  # noqa: E402


def _slug(story):
    return 'news-' + str(abs(hash(story.get('url') or story.get('title') or '')) % 10 ** 8)


def _pack_entry(story, ledger):
    """brain.py's pack shape, built from the ledger. Each claim carries its two publishers and their quotes."""
    sources, claims = [], []
    for c in ledger['claims']:
        srcs = []
        for s in c['sources']:
            if not any(x['url'] == s['url'] for x in sources):
                sources.append({'org': s['publisher'], 'url': s['url'], 'quotes': [s['quote']]})
            srcs.append({'org': s['publisher'], 'url': s['url'], 'quotes': [s['quote']]})
        claims.append({'id': c['id'], 'text': c['text'], 'sources': srcs})
    return {'id': _slug(story), 'topic': story['title'], 'sources': sources, 'claims': claims,
            'news_publishers': [s['org'] for s in sources]}


def gate_body(url):
    """The page text the GATE will check a quote against.

    2026-12-12: the ledger used to quote news_feed.body_text(), which joins the headline onto the first paragraph.
    The gate reads the page through sourcepack.page_text_from_raw(), where the headline and the paragraph are not
    contiguous, so the quote was 'not found verbatim' and the build died at evidence C02 on a page that was fine.
    Build the quote from the same extraction the gate uses and the two cannot disagree.
    """
    import sourcepack
    return sourcepack.page_text_from_raw(url, sourcepack.get(url))


_FEED_TITLES = None


def _other_titles(story):
    """Every other story's headline in today's feeds. A page's nav strip is made of these, so a sentence that IS one
    of them is a link rather than a proposition (measured 2026-12-12, run 48936343088)."""
    global _FEED_TITLES
    if _FEED_TITLES is None:
        try:
            items, _ = nf.poll()
            _FEED_TITLES = [i['title'] for i in items if i.get('title')]
        except Exception:
            _FEED_TITLES = []
    own = {story.get('title'), (story.get('second') or {}).get('title')}
    return [t for t in _FEED_TITLES if t not in own]


def fresh_text(url):
    """The same page, fetched again, so a quote can be checked twice. The pack is built from one extraction and the
    run builds its quote check from its own; when those two disagree the run dies at evidence (measured 2026-12-12,
    run 48935115962, three ratopati quotes the run's fetch did not contain)."""
    import sourcepack
    return sourcepack.page_text_from_raw(url, sourcepack.get(url))


def attempt(story):
    """One story: fetch, build the ledger, judge it. Returns (entry|None, verdict text)."""
    texts = nf.fetch_story_text(story)
    for side in (texts['first'], texts.get('second') or {}):
        if side.get('url'):
            try:
                side['text'] = gate_body(side['url'])
            except Exception as exc:
                side['error'] = type(exc).__name__ + ': ' + str(exc)[:120]
    first, second = texts['first'], texts.get('second') or {}
    if not first.get('text') or not second.get('text'):
        return None, 'bodies: first %d chars, second %d chars' % (
            len(first.get('text') or ''), len(second.get('text') or ''))
    # 2026-12-12: the unit is a whole sentence when the lane is paraphrase. Measured on the RPP convention story:
    # build_ledger's longest-shared-span rule gave two claims and both were noun phrases (a party name, a job title),
    # so the body-supply check refused a story that carries a dozen propositions. mine_ledger keeps every rule and
    # takes one sentence per proposition, each one carried by a second publisher's page. In the strict lane the
    # sentence has to be word for word in both pages, which almost never happens, so strict keeps the span rule it
    # has always used.
    verify = {}
    for side in (first, second):
        try:
            verify[side['url']] = fresh_text(side['url'])
        except Exception as exc:
            side['verify_error'] = type(exc).__name__ + ': ' + str(exc)[:120]
    from fact_rules import evidence_lane
    if evidence_lane() == 'paraphrase':
        ledger = nc.mine_ledger(story['title'], [first, second], verify=verify,
                                other_titles=_other_titles(story))
    else:
        ledger = nc.build_ledger(story['title'], first, second)
    if not ledger['claims']:
        return None, 'ledger: ' + ledger.get('refused', 'no claims')
    pages = [{'url': first['url'], 'text': first['text']}, {'url': second['url'], 'text': second['text']}]
    errors = validate_ledger(ledger, pages, path='news')
    if errors:
        return None, 'gate: ' + '; '.join(errors[:4])
    # 2026-12-12: a story the body cannot be filled from is not a story this path can build. The check already
    # exists downstream (topic_supply, before the writer); running it here costs nothing and lets the sweep move to
    # the next story instead of writing a pack that the chain will refuse at S1. Nothing is loosened: the minimum is
    # the same four propositions, and a story that yields fewer is still refused, just earlier and cheaper.
    import topic_supply as ts
    ok, why = ts.can_support(ledger, 'ne', path='news')
    if not ok:
        return None, why
    return _pack_entry(story, ledger), 'ok: %d claims' % len(ledger['claims'])


def sweep_log(row, path=HERE.parent / 'assets/facts/news_sweep_log.jsonl'):
    """One line per story tried, with the gate that refused it. main asked for the RATE, not one day's sample."""
    try:
        with open(path, 'a', encoding='utf-8') as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + '\n')
    except Exception:
        pass


def main():
    out = Path(sys.argv[sys.argv.index('--out') + 1]) if '--out' in sys.argv else HERE.parent / 'assets/facts/news_pack.json'
    tries = int(sys.argv[sys.argv.index('--tries') + 1]) if '--tries' in sys.argv else 4
    import os
    if os.environ.get('KB_NEWS_DOCS') == '1':
        import news_docs
        entry, verdict = news_docs.build()
        print('docs: ' + verdict, flush=True)
        sweep_log({'source': 'document', 'verdict': verdict})
        if entry:
            pack = {'_note': 'Built automatically by scripts/news_docs.py from an official document. '
                             'Not wired into the posting path.', 'facts': [entry]}
            out.write_text(json.dumps(pack, ensure_ascii=False, indent=1))
            print('WROTE %s fact=%s' % (out, entry['id']), flush=True)
            return 0
        print('DOC PATH PRODUCED NOTHING: ' + verdict, flush=True)
        return 1
    items, report = nf.poll()
    print('feeds:', ', '.join('%s %s(%d)' % (r['publisher'], r['status'], r['count']) for r in report), flush=True)
    # 2026-12-12: "point it at today's best YouTube-signalled topic" - a hint filters the candidates to that subject,
    # so the YouTube signal decides WHAT and the feeds still decide whether it can be proved.
    hint = sys.argv[sys.argv.index('--topic-hint') + 1] if '--topic-hint' in sys.argv else ''
    hint_stems = {t[:4] for t in nc.tokens(hint)} if hint else set()
    seen, tried = set(), 0
    for story in nf.candidates(items):
        if hint_stems and not (hint_stems & {t[:4] for t in nc.tokens(story['title'])}):
            continue
        if story['title'] in seen:
            continue
        seen.add(story['title'])
        if tried >= tries:
            break
        tried += 1
        entry, verdict = attempt(story)
        print('try %d: %s | %s -> %s' % (tried, story['publisher'], story['title'][:70], verdict), flush=True)
        sweep_log({'source': 'feed', 'publisher': story['publisher'], 'title': story['title'], 'verdict': verdict})
        if entry:
            pack = {'_note': 'Built automatically by scripts/news_story.py from two live publishers, strict lane. '
                             'Not wired into the posting path.', 'facts': [entry]}
            out.write_text(json.dumps(pack, ensure_ascii=False, indent=1))
            print('WROTE %s fact=%s' % (out, entry['id']), flush=True)
            return 0
    print('NO STORY CLEARED after %d tries' % tried, flush=True)
    return 1


if __name__ == '__main__':
    sys.exit(main())
