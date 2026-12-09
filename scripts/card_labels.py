"""Card labels: a short clean phrase, or nothing at all (pk 2026-12-10 via main).

Run 48418238855 put research.topic straight into the card header and the header read
  THIS RESULTS IN BROADLY EVIDENT "STRIPES" FROM WHICH THE PAST MAGNETIC FIELD
- a cut sentence, on every frame. pk's rule: a card label must be a short clean noun phrase,
and a missing label is fine while a broken one is not.

The full topic still drives stock search and the visual coverage gate; only what a viewer READS
is cleaned here.

The fact counter has the same job: a number belongs only on a line that carries a verified
claim, so a re-hook or a glue line never becomes "FACT 2 OF 4".
"""
import re

MAX_LABEL_WORDS = 9
# A label that opens with one of these is the tail of a sentence, not a name for the story.
_OPENERS = {'this', 'these', 'those', 'it', 'its', 'they', 'that', 'there', 'he', 'she', 'we', 'you',
            'such', 'which', 'what', 'who', 'when', 'where', 'while', 'but', 'and', 'so', 'then'}
# A relative pronoun means a clause follows: the phrase is a fragment, not a label.
_RELATIVE = {'which', 'that', 'who', 'whose', 'where', 'when', 'while', 'whom'}
_SMALL = {'the', 'a', 'an', 'of', 'on', 'in', 'is', 'are', 'was', 'were', 'and', 'or', 'to', 'at', 'by',
          'for', 'with', 'from', 'as', 'than', 'into', 'over', 'under', 'about', 'its', 'their'}


def clean_label(topic):
    """A short clean label from a story topic, or '' when the topic is not one.

    Takes the whole leading phrase when that phrase is already clean; never shortens word by
    word and never picks a trailing fragment. '' means the renderer draws no label at all.
    """
    t = str(topic or '').strip()
    if not t:
        return ''
    t = re.sub(r'=+\s*[^=]*\s*=+', ' ', t)             # wiki section markers
    t = re.sub(r'\s+', ' ', t).strip().strip('"\u201c\u201d\'')
    t = re.split(r'(?<![A-Z])\.\s', t)[0].rstrip('.')  # first sentence, but 'T. rex' stays whole
    t = re.split(r'[;:]', t)[0]
    t = re.split(r'\s+[\u2013\u2014-]\s+', t)[0]       # a dash starts a new thought
    t = re.split(r'(?<!\d),(?!\d)', t)[0].strip()       # a comma ends the label ('1,350' stays whole)
    words = t.split()
    if not words or len(words) > MAX_LABEL_WORDS:
        return ''
    low = [w.strip('.,;:!?"\u201c\u201d()').lower() for w in words]
    if low[0] in _OPENERS:
        return ''
    if any(w in _RELATIVE for w in low[1:]):
        return ''
    if all(w in _SMALL or len(w) < 3 for w in low):
        return ''
    return t.strip('.,;:')


def fact_numbers(lines):
    """{line index: (k, n)} for the lines that carry a verified claim, in spoken order.

    The hook and the takeaway keep their own labels, and a line with no claim (re-hook, fixed
    reaction, glue) is never a fact. Returns {} when fewer than two claim lines remain, so the
    counter is dropped rather than counting to one.
    """
    lines = list(lines or [])
    idxs = [i for i, l in enumerate(lines)
            if l.get('role') not in ('hook', 'takeaway') and (l.get('claims') or [])]
    if len(idxs) < 2:
        return {}
    return {i: (k + 1, len(idxs)) for k, i in enumerate(idxs)}
