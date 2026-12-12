#!/usr/bin/env python3
"""Build the per-story posting caption (pk 2026-12-01: "Captions should be different, hashtag add").

Writes <storydir>/caption_post.txt:
  line 1: the story's own hook text (the reel's checked words, nothing invented at post time)
  line 2: 'Source: <org>' naming the fact's source orgs, when the story research carries them
          (pk 2026-12-09 via main, 'remove': the facts are true, so the caption names the source;
          the old 'AI voiceover - fictional dialogue' disclosure line is REMOVED on pk's word)
  line 3: the fixed house hashtags plus hashtags derived from the story's topic words

Deterministic: no model call, no network. Fails closed (exit 1) when the story data is missing,
so a broken caption never becomes a silent template post.
The Buffer gate still applies every other rule (caption present, length, channel, cap).
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from card_labels import clean_label   # a hashtag comes from a clean label, never from a cut sentence

HOUSE_TAGS = ['#khabarminute', '#facts']
STOP = {'the', 'a', 'an', 'of', 'on', 'in', 'is', 'are', 'was', 'were', 'and', 'or', 'to', 'at', 'by',
        'for', 'with', 'about', 'than', 'that', 'this', 'it', 'its', 'how', 'what', 'why', 'many', 'much',
        'percent', 'number', 'around', 'over', 'under', 'more', 'less', 'most', 'some', 'new',
        # hedges, modals and filler are never hashtags (jupiter caption 2026-12-09 shipped #possible #could)
        'possible', 'could', 'would', 'should', 'might', 'may', 'can', 'will', 'been', 'being', 'have', 'has',
        'had', 'also', 'very', 'into', 'from', 'their', 'they', 'there', 'which', 'when', 'then', 'but', 'not',
        'small', 'large', 'big', 'such', 'these', 'those', 'while', 'being', 'both', 'each', 'other', 'only'}
MAX_TOPIC_TAGS = 4
MAX_LEN = 2000


def _fit(text, limit):
    """The text cut to `limit` characters at a word boundary, keeping its language. Empty in, empty out."""
    text = ' '.join((text or '').split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if ' ' in cut:
        cut = cut[:cut.rfind(' ')]
    return cut.rstrip(' ,.;:-')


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


def source_orgs(research):
    """Distinct source orgs from the story research, order kept (claims first, then top-level)."""
    orgs = []
    for c in research.get('claims', []):
        for src in c.get('sources', []):
            o = (src.get('publisher') or src.get('org') or '').strip()
            if o and o not in orgs:
                orgs.append(o)
    for src in research.get('sources') or []:
        o = (src.get('publisher') or src.get('org') or '').strip()
        if o and o not in orgs:
            orgs.append(o)
    return orgs


def main():
    story = Path(sys.argv[1] if len(sys.argv) > 1 else 'new-story')
    script = json.loads((story / 'script.json').read_text())
    research = json.loads((story / 'research.json').read_text())
    lines = script.get('lines') or []
    hook = next((l.get('text', '').strip() for l in lines if l.get('role') == 'hook'), '') or \
        (lines[0].get('text', '').strip() if lines else '')
    topic = (research.get('topic') or '').strip()
    if not hook and not topic:
        sys.exit('no hook or topic in the story data; refusing to invent caption text')
    # 2026-12-12 (audit): a hook over 150 characters fell back to the ENGLISH research topic, so a Nepali reel could go
    # out with an English first caption line. The hook is the reel's own spoken words; when it is long, it is shortened
    # at a word boundary, never swapped for another language.
    first = _fit(hook, 150) if hook else topic
    src = source_orgs(research)
    middle = ['Source: ' + ' + '.join(src[:2])] if src else []
    # pk 2026-12-10 via main: run 48418238855 shipped #results #broadly #evident #stripes. The
    # STOP list from #30 was running; those words simply are not stop words - they came from
    # research.topic, which was a cut sentence. Hashtags now come from the clean card label, and
    # a topic that does not reduce to one contributes no hashtags at all (house tags only).
    tags = HOUSE_TAGS + topic_tags(clean_label(topic))
    caption = '\n'.join([first] + middle + [' '.join(tags)])
    if len(caption) > MAX_LEN:
        caption = '\n'.join([topic[:150]] + middle + [' '.join(tags)])
    (story / 'caption_post.txt').write_text(caption + '\n')
    # 2026-12-12 (main): YouTube takes a title. The story's own headline, short and plain, one line, and never invented
    # here: the research topic is the headline the pack carries, the hook is the fallback, and the caption the last.
    # main 2026-12-12: the title is the hook the reel opens with, in the reel's own language. It used to come from the
    # research topic, which on a Nepali reel can still be the English topic line - a Nepali channel posting an English
    # title. The hook is the words the viewer hears first; the topic and the caption are only fallbacks.
    title = ' '.join((hook or topic or caption).split())[:100]
    (story / 'title.txt').write_text(title + '\n')
    print('posting caption built (%d chars, %d hashtags)' % (len(caption), caption.count('#')))


if __name__ == '__main__':
    main()
