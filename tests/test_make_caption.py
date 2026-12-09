import json
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
import make_caption as mc

ROOT = pathlib.Path(__file__).resolve().parents[1]


def make_story(tmp_path, hook='About 71 percent. How about that?', topic="About 71 percent of the Earth's surface is water-covered",
               sources=None):
    (tmp_path / 'script.json').write_text(json.dumps({'lines': [
        {'n': 1, 'role': 'hook', 'text': hook},
        {'n': 2, 'role': 'body', 'text': 'body line'}]}))
    claims = [{'id': 'c1', 'text': 'x', 'sources': sources}] if sources else []
    (tmp_path / 'research.json').write_text(json.dumps({'topic': topic, 'claims': claims}))


def build(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)
    r = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'make_caption.py'), str(tmp_path)],
                       capture_output=True, text=True, cwd=ROOT)
    return r


def test_caption_has_hook_and_hashtags_and_no_ai_text(tmp_path, monkeypatch):
    # pk 2026-12-09 ('remove'): the AI disclosure line is out of the caption completely.
    make_story(tmp_path)
    r = build(tmp_path, monkeypatch)
    assert r.returncode == 0, r.stderr
    cap = (tmp_path / 'caption_post.txt').read_text()
    lines = cap.strip().split('\n')
    assert lines[0] == 'About 71 percent. How about that?'
    assert 'AI' not in cap and 'voiceover' not in cap and 'fictional' not in cap
    assert '#khabarminute' in lines[1] and '#facts' in lines[1]
    assert '#earth' in lines[1] and '#water' in lines[1]
    assert 'percent' not in lines[1].split()  # stopwords and short words dropped
    assert len(cap) <= 2000


def test_caption_names_source_orgs_when_present(tmp_path, monkeypatch):
    # GLM audit + pk 2026-12-09: the facts are true, so the caption names the source.
    srcs = [{'publisher': 'nasa.gov', 'url': 'https://a', 'quote': 'q'},
            {'publisher': 'chandra.harvard.edu', 'url': 'https://b', 'quote': 'q2'}]
    make_story(tmp_path, sources=srcs)
    r = build(tmp_path, monkeypatch)
    assert r.returncode == 0, r.stderr
    lines = (tmp_path / 'caption_post.txt').read_text().strip().split('\n')
    assert lines[1] == 'Source: nasa.gov + chandra.harvard.edu'
    assert lines[2].startswith('#khabarminute')


def test_falls_back_to_topic_when_hook_missing(tmp_path, monkeypatch):
    (tmp_path / 'script.json').write_text(json.dumps({'lines': []}))
    (tmp_path / 'research.json').write_text(json.dumps({'topic': 'Volcanoes of the world'}))
    r = build(tmp_path, monkeypatch)
    assert r.returncode == 0, r.stderr
    cap = (tmp_path / 'caption_post.txt').read_text()
    assert cap.startswith('Volcanoes of the world')
    assert '#volcanoes' in cap


def test_refuses_to_invent_text(tmp_path, monkeypatch):
    (tmp_path / 'script.json').write_text(json.dumps({'lines': []}))
    (tmp_path / 'research.json').write_text(json.dumps({'topic': ''}))
    r = build(tmp_path, monkeypatch)
    assert r.returncode == 1
    assert not (tmp_path / 'caption_post.txt').exists()


def test_topic_tags_skip_stopwords_and_cap_count():
    tags = mc.topic_tags('the many oceans and the seas of the blue planet earth')
    assert len(tags) <= mc.MAX_TOPIC_TAGS
    assert all(t.startswith('#') for t in tags)
    assert '#the' not in tags and '#and' not in tags and '#of' not in tags
