import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
import nepali_pass as np

CLAIMS = [
    {'id': 'c1', 'text': 'Nepal imported 1,200 MW in 2023.',
     'sources': [{'org': 'NEA', 'url': 'https://example.invalid', 'quotes': ['Nepal imported 1,200 MW in 2023.']}]},
    {'id': 'c2', 'text': 'Tariffs rose every year since 2015.',
     'sources': [{'org': 'NEA', 'url': 'https://example.invalid', 'quotes': ['Tariffs rose every year since 2015.']}]},
    {'id': 'c3', 'text': 'A claim with a source but no quote behind it.',
     'sources': [{'org': 'NEA', 'url': 'https://example.invalid'}]},
]
EN = [
    {'n': 1, 'text': 'Nepal imported 1,200 MW in 2023.', 'claims': ['c1'], 'emotion': 'curious', 'role': 'hook'},
    {'n': 2, 'text': 'Tariffs rose every year since 2015.', 'claims': ['c2'], 'emotion': 'serious', 'role': 'body'},
]
NE_OK = [
    {'n': 1, 'text': 'नेपालले सन् 2023 मा 1,200 मेगावाट आयात गर्यो।'},
    {'n': 2, 'text': 'सन् 2015 देखि महसुल हरेक वर्ष बढ्यो।'},
]


def fake_run(lines):
    """Stands in for llm.run: returns the given Nepali lines, ignoring the prompt.

    llm.run returns (parsed_object, provider_meta) whenever a shape is passed - that is its only
    success return, and every other shaped caller in the chain unpacks the pair. The double used to
    return a bare dict, which is what let the real call site keep reading the tuple as an object and
    crash with AttributeError("'tuple' object has no attribute 'get'") the first time a Nepali line
    reached it in production.
    """
    def run(role, prompt, **kw):
        assert role == 'nepali'
        return {'lines': lines}, {'provider': 'test', 'model': 'fake', 'role': 'nepali'}
    return run


def run_translate(ne_lines, english=None):
    return np.translate(english or EN, CLAIMS, fake_run(ne_lines), topic='t')


def test_good_translation_ships_with_english_structure_copied():
    lines, rep = run_translate(NE_OK)
    assert rep.get('errors') in (None, []), rep
    assert [l['text'] for l in lines] == [x['text'] for x in NE_OK]
    # structure comes from the verified English lines, not from the model
    assert [l['claims'] for l in lines] == [['c1'], ['c2']]
    assert [l['emotion'] for l in lines] == ['curious', 'serious']
    assert [l['role'] for l in lines] == ['hook', 'body']


def test_changed_number_is_rejected():
    bad = [dict(NE_OK[0], text='नेपालले सन् 2023 मा 1,500 मेगावाट आयात गर्यो।'), NE_OK[1]]
    lines, rep = run_translate(bad)
    assert lines == [] and any('changed its numbers' in e for e in rep['errors']), rep


def test_claim_without_a_quote_is_rejected():
    # c3 has a source but no quote behind it: it was never word-for-word verified, so it cannot ship.
    only_c3 = [{'n': 1, 'text': 'A claim with a source but no quote behind it.', 'claims': ['c3'],
                'emotion': 'serious', 'role': 'body'}]
    lines, rep = np.translate(only_c3, CLAIMS, fake_run([{'n': 1, 'text': 'स्रोत छ तर उद्धरण छैन।'}]), topic='t')
    assert lines == [] and any('no source quote' in e for e in rep['errors']), rep


def test_latin_text_is_rejected():
    bad = [dict(NE_OK[0], text='Nepal imported 1,200 मेगावाट सन् 2023 मा।'), NE_OK[1]]
    lines, rep = run_translate(bad)
    assert lines == [] and any('Devanagari' in e or 'Latin' in e for e in rep['errors']), rep


def test_wrong_line_count_is_rejected():
    lines, rep = run_translate(NE_OK[:1])
    assert lines == [] and rep['errors'], rep


def test_empty_line_is_rejected():
    bad = [dict(NE_OK[0], text='   '), NE_OK[1]]
    lines, rep = run_translate(bad)
    assert lines == [] and any('empty' in e for e in rep['errors']), rep


def test_word_budget_hint_reaches_the_translator():
    # pk 2026-12-11 via main: a rendering that misses only the word window is asked again with the
    # budget spelled out. The hint has to reach the model prompt, or the retry is a repeat, not a retry.
    seen = {}

    def run(role, prompt, **kw):
        seen['prompt'] = prompt
        return {'lines': NE_OK}, {'provider': 'test', 'model': 'fake', 'role': 'nepali'}

    hint = 'the previous rendering had 64 words and this reel needs 65 to 85'
    np.translate(EN, CLAIMS, run, topic='t', word_hint=hint)
    assert hint in seen['prompt']
    assert 'Word budget' in seen['prompt']
    # and with no hint the prompt stays clean, so a first attempt is never nudged
    np.translate(EN, CLAIMS, run, topic='t')
    assert 'Word budget' not in seen['prompt']
