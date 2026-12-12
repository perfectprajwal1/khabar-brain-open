"""Content-drift check (pk 4:34 AM review of the onion video, via Claude's review).

The writer gets verbatim anchors as HINTS, not limits, so lines drift from the
evidence: onion line 7 said "a city nickname" (the claim says the city's NAME),
line 2 said "major hub for growing huge amounts" (the quote says "once known for
growing large amounts"), and the header was "Why onions make you cry" while the
script never mentioned crying.

Deterministic gates, no model:
- every content word (alpha, len>=4, not a stopword) and every number in a line
  must appear in the union of its CITED claims' supporting quotes
- every content word of the pack topic must appear somewhere in the script lines
  (the script must actually address the topic)
Uncited hook/takeaway lines are exempt from the word check (they must be genuine
nonfactual questions, which the script reviewer already checks).
"""
import json
import re
import sys
from pathlib import Path

STOP = {'what', 'when', 'where', 'which', 'why', 'how', 'does', 'do', 'did', 'is', 'are', 'was', 'were',
        'the', 'a', 'an', 'and', 'or', 'but', 'of', 'in', 'on', 'at', 'to', 'for', 'with', 'by', 'from',
        'that', 'this', 'these', 'those', 'it', 'its', 'we', 'you', 'they', 'them', 'their', 'our', 'your',
        'still', 'today', 'once', 'also', 'just', 'even', 'most', 'more', 'some', 'any', 'each', 'every',
        'into', 'over', 'under', 'after', 'before', 'between', 'about', 'there', 'here', 'then', 'than',
        'make', 'makes', 'made', 'turns', 'turn', 'out', 'comes', 'come', 'named', 'name', 'like', 'reach',
        'helps', 'help', 'pick', 'right', 'same', 'share', 'root', 'sort', 'group', 'ones'}


def _content_words(text):
    words = set(w for w in re.findall(r"[a-z']+", text.lower()) if len(w) >= 4 and w not in STOP)
    nums = set(re.findall(r'\d+(?:\.\d+)?', text))
    return words, nums


def _stem(w):
    # inflections of the same word are the same content word (spins~spin, recorded~record)
    if w.endswith('ies') and len(w) > 5:
        return w[:-3] + 'y'
    for suf in ('ing', 'ed', 'es', 's'):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[:-len(suf)]
    return w


def _pool_words(text):
    return {w for w in re.findall(r"[a-z']+", text.lower())}


def _covered(word, pool_text):
    return word in pool_text or _stem(word) in {_stem(w) for w in _pool_words(pool_text)}


def _quote_pool(line, claims_by_id):
    pool = ''
    for cid in line.get('claims', []):
        c = claims_by_id.get(cid, {})
        pool += ' ' + c.get('text', '')
        for s in c.get('sources', []):
            pool += ' ' + s.get('quote', '')
            for q in s.get('quotes', []) or []:
                pool += ' ' + q
    return pool.lower()


def check_lines(lines, claims):
    """Returns [(line_n, missing_words)] for cited lines whose content words are
    absent from their cited claims' quotes."""
    claims_by_id = {c['id']: c for c in claims}
    problems = []
    for line in lines:
        if not line.get('claims'):
            continue
        pool = _quote_pool(line, claims_by_id)
        # Approved edge glue (edge_glue.py) is uncited BY DESIGN, like the fixed re-hook:
        # strip it so only the verbatim quoted core faces the cited-quote word check.
        from edge_glue import strip_edge_glue
        words, nums = _content_words(strip_edge_glue(line.get('text', '')))
        missing = sorted(w for w in nums if w not in pool) + sorted(w for w in words if not _covered(w, pool))
        if missing:
            problems.append((line.get('n'), missing))
    return problems


def check_topic(topic, lines):
    """Every content word of the topic must appear in the script, so the reel
    actually addresses its topic (catches the crying-header/Chicago-script case)."""
    body = ' '.join(l.get('text', '') for l in lines).lower()
    words, nums = _content_words(topic)
    return sorted(w for w in nums if w not in body) + sorted(w for w in words if not _covered(w, body))


def run(out_dir):
    out = Path(out_dir)
    # The gate compares the script against English quotes and an English topic. When the reel is voiced in another
    # language, script_humanized.json holds the spoken lines, so the gate reads the pre-translation English lines.
    _en = out / 'script-en.json'
    script = json.loads((_en if _en.exists() else out / 'script_humanized.json').read_text())
    # 2026-12-12: the news path never writes expanded-ledger.json - its ledger is the pack, and validate() has already
    # judged it - so the drift gate crashed with FileNotFoundError on the first news script that passed the validator
    # (run 48943326862, "## Draft passed the validator" then a bare FileNotFoundError). The gate still runs: it reads
    # the same claims from research.json, which every path writes.
    _ledger_path = out / 'expanded-ledger.json'
    if _ledger_path.exists():
        ledger = json.loads(_ledger_path.read_text())
    else:
        _research = json.loads((out / 'research.json').read_text())
        ledger = {'topic': _research.get('topic', ''), 'claims': _research.get('claims', [])}
    claims = ledger.get('ledger', ledger).get('claims', [])
    lines = script.get('lines', [])
    line_problems = check_lines(lines, claims)
    topic_missing = check_topic(ledger.get('ledger', ledger).get('topic', ''), lines)
    problems = (['line %s drifts from cited evidence: %s' % (n, ', '.join(miss)) for n, miss in line_problems]
                + (['script never addresses topic words: %s' % ', '.join(topic_missing)] if topic_missing else []))
    return problems


if __name__ == '__main__':
    problems = run(sys.argv[1])
    print(json.dumps({'ok': not problems, 'problems': problems}, indent=2))
    if problems:
        raise SystemExit('content drift: ' + '; '.join(problems))
