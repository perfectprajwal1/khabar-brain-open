"""pk 2026-12-10 via main: a card label is a short clean phrase or nothing at all, and only a
line that carries a verified claim gets a fact number.

Run 48418238855 (seafloor stripes) printed research.topic as the header on every frame -
  THIS RESULTS IN BROADLY EVIDENT "STRIPES" FROM WHICH THE PAST MAGNETIC FIELD
- and numbered the re-hook line ("But that's not the full story.") as FACT 2 OF 4. Both read as
careless, and both are decided here, not in the renderer.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import card_labels


def test_the_cut_sentence_from_run_48418238855_gets_no_label():
    assert card_labels.clean_label('This results in broadly evident "stripes" from which the past magnetic field') == ''


def test_a_clean_topic_is_kept_whole():
    assert card_labels.clean_label('Seafloor stripes record magnetic flips') == 'Seafloor stripes record magnetic flips'
    assert card_labels.clean_label('Wood frogs freeze solid each winter') == 'Wood frogs freeze solid each winter'


def test_only_the_leading_phrase_is_used_never_a_trailing_fragment():
    assert card_labels.clean_label('At a spreading center, basaltic magma rises') == 'At a spreading center'


def test_digit_group_commas_are_not_clause_breaks():
    assert card_labels.clean_label('Yellowstone has 1,500 to 2,500 earthquakes a year') == \
        'Yellowstone has 1,500 to 2,500 earthquakes a year'


def test_an_abbreviation_is_not_a_sentence_end():
    assert card_labels.clean_label('T. rex closest living relatives are birds') == 'T. rex closest living relatives are birds'


def test_a_clause_or_an_over_long_topic_is_not_a_label():
    assert card_labels.clean_label('The frog that freezes solid in winter') == ''
    assert card_labels.clean_label('The Deepest Fish Ever Filmed Is a Snailfish 8,145 Metres Down') == ''


def test_wiki_section_markers_never_reach_the_label():
    assert '=' not in card_labels.clean_label('=== Volcanism === Tidal heating')


def test_empty_topic_is_no_label():
    assert card_labels.clean_label('') == ''
    assert card_labels.clean_label(None) == ''


def _line(role, claims, text='x'):
    return {'n': 1, 'role': role, 'claims': claims, 'text': text}


def test_only_claim_lines_are_facts():
    lines = [_line('hook', ['c1']), _line('body', ['c1']), _line('rehook', []),
             _line('body', ['c2']), _line('body', ['c3']), _line('takeaway', [])]
    assert card_labels.fact_numbers(lines) == {1: (1, 3), 3: (2, 3), 4: (3, 3)}


def test_a_single_claim_line_drops_the_counter():
    assert card_labels.fact_numbers([_line('hook', ['c1']), _line('body', ['c1']), _line('takeaway', [])]) == {}


def test_glue_lines_alone_are_not_facts():
    assert card_labels.fact_numbers([_line('hook', ['c1']), _line('rehook', []), _line('fixed', []),
                                     _line('takeaway', [])]) == {}
