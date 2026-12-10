"""Decides what the auto chain does after a failed top or join run. No network.

Never loosens a gate: a retry is just a fresh automatic pick (the used ledger and every gate stay as they are).
Outcomes: retry | stop-provider | stop-no-stories | stop-cap.
"""
import json
import os
import re
import sys

SAY = {
    'retry': 'RETRY: the last pick failed for a reason a fresh pick can fix, so the chain tries another story.',
    'stop-provider': 'TEXT PROVIDER LIMIT: the model answered 429/quota, so no reel was produced, this slot is missed and nothing was posted. Not a quiet day.',
    'stop-no-stories': 'NO STORIES LEFT: every ranked candidate has been tried, so no reel was produced and this slot is missed.',
    'stop-cap': 'DAILY CAP: the maximum number of story attempts for today is used up, so this slot is missed.',
}

PROVIDER = re.compile(r'429|quota|rate.?limit|resource_exhausted|too many requests|limit reached', re.I)


def decide(attempts_24h, cap, failure_text, untried):
    """untried: None when unknown (join failure), else the number of ranked candidates not yet tried."""
    if PROVIDER.search(failure_text or ''):
        return 'stop-provider'
    if untried is not None and untried <= 0:
        return 'stop-no-stories'
    if attempts_24h >= cap:
        return 'stop-cap'
    return 'retry'


def untried_from(art):
    try:
        sel = json.load(open(os.path.join(art, 'selection.json')))
        tried = {t.get('topic') for t in json.load(open(os.path.join(art, 'topic_attempts.json')))}
        ranked = [r[1] for r in sel.get('ranking', [])]
        return len([r for r in ranked if r not in tried])
    except Exception:
        return None


def main():
    art = sys.argv[1] if len(sys.argv) > 1 else ''
    attempts = int(os.environ.get('ATTEMPTS_24H', '0'))
    cap = json.load(open('assets/auto_post.json')).get('max_story_attempts_per_day', 4)
    text = ''
    if art and os.path.isdir(art):
        for n in os.listdir(art):
            if n.endswith('.json') and n in ('failure-log.json', 'recovery-summary.json', 'topic_attempts.json'):
                text += open(os.path.join(art, n)).read()
    untried = untried_from(art) if art and os.path.isdir(art) else None
    out = decide(attempts, cap, text, untried)
    print(out)
    line = SAY.get(out, out)
    print(line)
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        open(summary, 'a').write('**%s**\n\n' % line)
    o = os.environ.get('GITHUB_OUTPUT')
    if o:
        open(o, 'a').write('decision=%s\n' % out)


if __name__ == '__main__':
    main()
