"""GLM 2026-12-05 fix 1: the shared per-cited-claim quote-support check the writer and
the humanizer both face (pk: 'Ask glm how to fix it for any new reel in future')."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
from two_step_script import quote_support_errors

PARA_CLAIM = [{'id': 'c1', 'text': 'Mars is a rocky planet.',
               'sources': [{'quote': 'Mars is a rocky planet orbiting the sun.'}]}]


def test_paraphrase_path_rejects_scope_word_and_name():
    lines = [{'n': 1, 'text': 'Earth is the only rocky planet worth study', 'claims': ['c1']}]
    errs = quote_support_errors(lines, PARA_CLAIM, paraphrase=True)
    assert any('absolutes' in e and 'only' in e for e in errs)
    assert any('name' in e and 'Earth' in e for e in errs)


def test_paraphrase_path_accepts_quote_words_dropped():
    lines = [{'n': 1, 'text': 'Mars is a rocky planet', 'claims': ['c1']}]
    assert quote_support_errors(lines, PARA_CLAIM, paraphrase=True) == []


def test_paraphrase_path_rejects_hedge_the_quotes_do_not_say():
    lines = [{'n': 1, 'text': 'Mars is about the rockiest planet', 'claims': ['c1']}]
    errs = quote_support_errors(lines, PARA_CLAIM, paraphrase=True)
    assert any('hedges' in e and 'about' in e for e in errs)


def test_pack_path_rejects_inflection_the_quotes_do_not_use():
    claim = [{'id': 'c1', 'text': 'the temperature change was recorded',
              'sources': [{'quote': 'the temperature change was recorded in the archive'}]}]
    lines = [{'n': 1, 'text': 'the temperature changed quickly', 'claims': ['c1']}]
    errs = quote_support_errors(lines, claim, paraphrase=False)
    assert errs and 'quote support' in errs[0]


def test_pack_path_accepts_verbatim_subsequence():
    claim = [{'id': 'c1', 'text': 'the temperature change was recorded',
              'sources': [{'quote': 'the temperature change was recorded in the archive'}]}]
    lines = [{'n': 1, 'text': 'the temperature change was recorded', 'claims': ['c1']}]
    assert quote_support_errors(lines, claim, paraphrase=False) == []


def test_discovery_quotes_list_shape_is_read():
    claim = [{'id': 'c1', 'text': 'Mars is a rocky planet.',
              'sources': [{'quotes': ['Mars is a rocky planet orbiting the sun.']}]}]
    lines = [{'n': 1, 'text': 'Mars is a rocky planet', 'claims': ['c1']}]
    assert quote_support_errors(lines, claim, paraphrase=True) == []


def test_uncited_lines_are_free():
    lines = [{'n': 1, 'text': 'What about anything else out there?', 'claims': []}]
    assert quote_support_errors(lines, PARA_CLAIM, paraphrase=True) == []


def test_unknown_claim_id_never_crashes():
    lines = [{'n': 1, 'text': 'anything at all here', 'claims': ['zz']}]
    assert quote_support_errors(lines, PARA_CLAIM, paraphrase=True) == []
