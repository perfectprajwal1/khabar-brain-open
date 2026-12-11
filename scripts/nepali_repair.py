"""Bounded register repair for the Nepali lines, before the voice (main 2026-12-11, GLM's rule).

A bounded repair pass, not a restyle: a line with no hits is left alone. A line with hits gets
deterministic surgery and is then re-checked:

  - split a sentence over the breath ceiling at its cause (किनभने), then at a subordinator, then at a comma,
    main clause first;
  - drop a heavy connector that opens a sentence, so the main point comes first.

Digits, names and claim ids are never touched: the surgery only adds sentence breaks and removes connector
words. Still dirty after MAX_ROUNDS means the line needs a different fact, not different wording, so the
caller fails closed rather than shipping it. Driven by blocking_hits only; retry_hits is not used here
because its 70-75 word band and hook budget contradict validate_draft's 65-85 band and the typography budget.
"""
import re

import talking_pass_ne as tp

MAX_ROUNDS = 3
CAUSE = 'किनभने'
SUBORDINATORS = ('जुन', 'जसले', 'जसका', 'जसको', 'भनेर', 'जब')
# Coordinating conjunctions are the next natural clause boundary after a cause or a subordinator: a sentence still
# over the breath ceiling after one split ("... समात्न वा अरू चिजमा ...", run 48709458730) can be split here
# instead of failing the reel closed. The ceiling itself is not touched.
CLAUSE_JOINERS = ('अनि', 'तर', 'वा')


def _sentences(text):
    parts = re.split(r'(?<=[।?!])\s*', (text or '').strip())
    return [p.strip() for p in parts if p.strip()]


def _join(sents):
    out = []
    for s in sents:
        s = s.strip().rstrip(' ,;:')
        if s and s[-1] not in '।?!':
            s += '।'
        out.append(s)
    return ' '.join(out)


def _split_long(sentence):
    """One over-long sentence into two short ones, main clause first. Anything else comes back unchanged."""
    body = sentence.rstrip('।?!').strip()
    if len(tp.words(body)) <= tp.MAX_WORDS:
        return [sentence]
    if CAUSE in body:
        head, tail = body.split(CAUSE, 1)
        if len(tp.words(head)) >= 3 and len(tp.words(tail)) >= 2:
            return [head.strip().rstrip(' ,;:') + '।', CAUSE + ' ' + tail.strip().rstrip(' ,;:') + '।']
    for sub in SUBORDINATORS + CLAUSE_JOINERS:
        if re.search(r'\s%s\s' % re.escape(sub), body):
            head, tail = re.split(r'\s%s\s' % re.escape(sub), body, maxsplit=1)
            if len(tp.words(head)) >= 3 and len(tp.words(tail)) >= 2:
                return [head.strip().rstrip(' ,;:') + '।', sub + ' ' + tail.strip().rstrip(' ,;:') + '।']
    if ',' in body:
        left, right = body.split(',', 1)
        if len(tp.words(left)) >= 3 and len(tp.words(right)) >= 3:
            return [left.strip().rstrip(' ,;:') + '।', right.strip().rstrip(' ,;:') + '।']
    return [sentence]


def repair_line(text, keep_digits=True, max_rounds=MAX_ROUNDS):
    """Returns (text, hits_before, hits_after, rounds)."""
    original_hits = tp.blocking_hits(text, keep_digits)
    current = text
    rounds = 0
    while rounds < max_rounds and tp.blocking_hits(current, keep_digits):
        rounds += 1
        sents = []
        for sentence in _sentences(current):
            sents.extend(_split_long(sentence))
        fixed = []
        for sentence in sents:
            stripped = tp.HEAVY_OPENERS.sub('', sentence).strip()
            fixed.append(stripped or sentence)
        nxt = _join(fixed)
        if nxt == current:
            break
        current = nxt
    return current, original_hits, tp.blocking_hits(current, keep_digits), rounds


def repair_lines(lines, keep_digits=True, protect=()):
    """Repair every line that has hits; leave the rest exactly as they are.

    protect: line numbers that keep their exact words (the frozen fixed lines, pk 2026-12-11 - their wording is
    decided once, not reworked by a repair pass). Returns (lines, report). report['dirty'] lists the lines still
    failing after the bounded repairs."""
    protected = {str(p) for p in (protect or ())}
    out = []
    report = {'keep_digits': keep_digits, 'max_rounds': MAX_ROUNDS, 'changed': 0, 'dirty': [], 'lines': [],
              'protected': sorted(protected)}
    for line in lines:
        if str(line.get('n')) in protected:
            out.append(dict(line))
            continue
        text = (line.get('text') or '').strip()
        new_text, before, after, rounds = repair_line(text, keep_digits)
        if before and after:
            report['dirty'].append('line %s: %s' % (line.get('n'), '; '.join(after)))
        if new_text != text:
            report['changed'] += 1
            report['lines'].append({'n': line.get('n'), 'before': text, 'after': new_text,
                                    'hits_before': before, 'hits_after': after, 'rounds': rounds})
        out.append(dict(line, text=new_text))
    return out, report


if __name__ == '__main__':
    import json
    import sys
    from pathlib import Path
    lines = json.loads(Path(sys.argv[1]).read_text())['lines']
    fixed, rep = repair_lines(lines)
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    for line in fixed:
        print(line['n'], line['text'])
