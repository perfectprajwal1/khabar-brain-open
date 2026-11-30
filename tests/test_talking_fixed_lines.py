import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'validator'))
import talking_pass as t


def test_approximator_drop_is_caught():
    assert t._approx_missing('About 40 species live here.', 'There are 40 species here.') == ['about']
    assert t._approx_missing('About 40 species live here.', 'Roughly about 40 species here.') == []


def test_fixed_uncited_lines_stay_verbatim():
    script = {'lines': [
        {'n': 1, 'text': 'About 40 species live here.', 'claims': ['c1'], 'emotion': 'surprised', 'role': 'hook'},
        {'n': 2, 'text': "But that's not the full story.", 'claims': [], 'emotion': 'curious', 'role': 'rehook'},
        {'n': 3, 'text': 'What should we explain next? Comment below.', 'claims': [], 'emotion': 'curious', 'role': 'takeaway'}]}
    def run(role, prompt, temperature=0.0):
        if role == 'humanizer':
            return {'lines': [
                {'n': 1, 'text': 'About 40 species live here.', 'claims': ['c1'], 'emotion': 'surprised', 'role': 'hook'},
                {'n': 2, 'text': 'But that is not the full story.', 'claims': [], 'emotion': 'curious', 'role': 'rehook'},
                {'n': 3, 'text': 'What should we explain next, comment below.', 'claims': [], 'emotion': 'curious', 'role': 'takeaway'}]}, {}
        return {'checks': [{'n': 1, 'ok': True}]}, {}
    human, _m, report = t.talk(script, [{'id': 'c1', 'text': 'About 40 species live here.', 'sources': [{'quote': 'About 40 species live here.'}]}], run)
    assert [l['text'] for l in human['lines']] == [l['text'] for l in script['lines']]


def test_rejected_rewrite_falls_back_to_verbatim():
    script = {'lines': [
        {'n': 1, 'text': 'About 40 species live here.', 'claims': ['c1'], 'emotion': 'surprised', 'role': 'hook'},
        {'n': 2, 'text': 'What should we explain next? Comment below.', 'claims': [], 'emotion': 'curious', 'role': 'takeaway'}]}
    def run(role, prompt, temperature=0.0):
        return {'lines': [
            {'n': 1, 'text': 'There are 40 species here.', 'claims': ['c1'], 'emotion': 'surprised', 'role': 'hook'},
            {'n': 2, 'text': 'What should we explain next? Comment below.', 'claims': [], 'emotion': 'curious', 'role': 'takeaway'}]}, {}
    human, _m, _r = t.talk(script, [{'id': 'c1', 'text': 'About 40 species live here.', 'sources': [{'quote': 'About 40 species live here.'}]}], run)
    assert [l['text'] for l in human['lines']] == [l['text'] for l in script['lines']]


def test_reword_that_adds_words_reverts_to_verbatim():
    script = {'lines': [
        {'n': 1, 'text': 'About 1,350 potentially active volcanoes worldwide.', 'claims': ['c1'], 'emotion': 'surprised', 'role': 'hook'}]}
    claims = [{'id': 'c1', 'text': 'There are about 1,350 potentially active volcanoes worldwide.', 'sources': [{'quote': 'There are about 1,350 potentially active volcanoes worldwide.'}]}]
    def run(role, prompt, temperature=0.0):
        if role == 'humanizer':
            return {'lines': [{'n': 1, 'text': 'About 1,350 potentially active volcanoes exist worldwide.', 'claims': ['c1'], 'emotion': 'surprised', 'role': 'hook'}]}, {}
        return {'checks': [{'n': 1, 'ok': True}]}, {}
    human, _m, report = t.talk(script, claims, run)
    assert human['lines'][0]['text'] == script['lines'][0]['text']
    assert report[0]['kept'] == 'verbatim'
