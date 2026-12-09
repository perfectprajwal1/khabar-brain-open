"""pk 2026-12-09 via main: every spoken line must be a whole sentence.

Run 48266617582 (Io) passed every truth gate and shipped
  '==== Volcanism ==== The tidal heating produced?'   (markup leaked into hook + caption)
  'Turns out, The tidal heating produced'             (sentence cut, no end punctuation)
  "by Io's forced orbital eccentricity ..."           (starts mid-thought)
  'Picture that for a moment.'                        (glue inside a sentence)
This gate rejects that script, and it never judges truth - only line shape.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import readability
import markup

IO_SCRIPT = [
    '==== Volcanism ==== The tidal heating produced?',
    'Turns out, The tidal heating produced',
    "by Io's forced orbital eccentricity has made it the most volcanically active world",
    'Picture that for a moment.',
    'in the Solar System, with hundreds of volcanic centers and extensive lava flows.',
    "But that's not the full story.",
    "So, Jupiter's moon Io is the most volcanically active world in the solar system",
    'with hundreds of volcanoes, some erupting lava fountains dozens',
    'of miles (or kilometers) high, though.',
    'What should we explain next? Comment below.',
]


def _lines(texts):
    return [{'n': i + 1, 'text': t} for i, t in enumerate(texts)]


def test_io_script_is_rejected():
    errs = readability.line_errors(_lines(IO_SCRIPT))
    assert errs, 'the broken Io script must not pass'
    assert any('markup' in e for e in errs)
    assert any('mid-thought' in e for e in errs)
    assert any('does not end a thought' in e for e in errs)


def test_clean_whole_sentence_script_passes():
    clean = [
        'Jupiter has a moon that never stops erupting.',
        'Io is the most volcanically active world in the solar system.',
        'Hundreds of volcanoes cover its surface.',
        'Some fountains rise dozens of miles high.',
        'Tidal heating keeps the rock molten underneath.',
        'That is why Io keeps turning itself inside out.',
        'The whole moon is squeezed as it orbits.',
        'What should we explain next? Comment below.',
    ]
    assert readability.line_errors(_lines(clean)) == []


def test_markup_is_stripped_at_the_source():
    assert markup.strip_markup('==== Volcanism ==== The tidal heating produced by Io') == 'The tidal heating produced by Io'
    assert '=' not in markup.strip_markup('== Foo == bar == baz == qux')
    fact = {'topic': 'T', 'claims': [{'text': '=== X === A claim.', 'sources': [{'quote': '== Y == quote'}]}]}
    cleaned = markup.clean_fact(fact)
    assert cleaned['claims'][0]['text'] == 'A claim.'
    assert cleaned['claims'][0]['sources'][0]['quote'] == 'quote'
    assert fact['claims'][0]['text'] == '=== X === A claim.'  # input untouched
