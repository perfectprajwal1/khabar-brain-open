#!/usr/bin/env python3
"""Build the per-story posting caption (pk 2026-12-01: "Captions should be different, hashtag add").

Writes <storydir>/caption_post.txt:
  line 1: the story's own hook text (the reel's checked words, nothing invented at post time)
  line 2: the fixed AI disclosure line from assets/auto_post.json, kept verbatim (the Buffer gate requires it)
  line 3: the fixed house hashtags plus hashtags derived from the story's topic words

Deterministic: no model call, no network. Fails closed (exit 1) when the story data or the
disclosure is missing, so a broken caption never becomes a silent template post.
The Buffer gate still applies every other rule (disclosure present, length, channel, cap).
"""
import json
import re
import sys
from pathlib import Path

HOUSE_TAGS = ['#khabarminute', '#facts']
STOP = {'the', 'a', 'an', 'of', 'on', 'in', 'is', 'are', 'was', 'were', 'and', 'or', 'to', 'at', 'by',
        'for', 'with', 'about', 'than', 'that', 'this', 'it', 'its', 'how', 'what', 'why', 'many', 'much',
        'percent', 'number', 'around', 'over', 'under', 'more', 'less', 'most', 'some', 'new'}
MAX_TOPIC_TAGS = 4
MAX_LEN = 2000


def topic_tags(topic):
    tags = []
    for w in re.findall(r'[A-Za-z][A-Za-z0-9]+', topic.lower()):
        if w in STOP or len(w) < 3:
            continue
        t = '#' + w[:24]
        if t not in tags and t not in HOUSE_TAGS:
            tags.append(t)
        if len(tags) >= MAX_TOPIC_TAGS:
            break
    return tags


def main():
    story = Path(sys.argv[1] if len(sys.argv) > 1 else 'new-story')
    cfg = json.loads(Path('assets/auto_post.json').read_text())
    disclosure = cfg.get('caption', '').strip()
    if not disclosure:
        sys.exit('auto_post.json has no disclosure caption; refusing to build a caption without it')
    script = json.loads((story / 'script.json').read_text())
    research = json.loads((story / 'research.json').read_text())
    lines = script.get('lines') or []
    hook = next((l.get('text', '').strip() for l in lines if l.get('role') == 'hook'), '') or \
        (lines[0].get('text', '').strip() if lines else '')
    topic = (research.get('topic') or '').strip()
    if not hook and not topic:
        sys.exit('no hook or topic in the story data; refusing to invent caption text')
    first = hook if hook and len(hook) <= 150 else topic
    tags = HOUSE_TAGS + topic_tags(topic or first)
    caption = '%s\n%s\n%s' % (first, disclosure, ' '.join(tags))
    if len(caption) > MAX_LEN:
        caption = '%s\n%s\n%s' % (topic[:150], disclosure, ' '.join(tags))
    (story / 'caption_post.txt').write_text(caption + '\n')
    print('posting caption built (%d chars, %d hashtags)' % (len(caption), caption.count('#')))


if __name__ == '__main__':
    main()
