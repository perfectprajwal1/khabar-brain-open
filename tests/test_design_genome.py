import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import design_genome
from design_genome import genome, varied_genome, load_history, record, PALETTES, CARD_TEMPLATES, FONTS


def test_genome_deterministic_per_story():
    a, b = genome('otter'), genome('otter')
    assert a['palette'] == b['palette'] and a['font'] == b['font'] and a['card_template'] == b['card_template']


def test_genome_varies_across_stories():
    specs = [genome(s) for s in ['otter', 'onion', 'wombat', 'venus', 'ice', 'bones', 'tardigrade', 'octopus']]
    accents = {s['palette']['accent'] for s in specs}
    assert len(accents) >= 3, 'stories should spread across palettes'


def test_genome_stays_on_brand():
    for s in ['x1', 'x2', 'x3', 'x4', 'x5']:
        g = genome(s)
        assert g['palette'] in PALETTES and g['font'] in FONTS and g['card_template'] in CARD_TEMPLATES


def test_beat_grid_math():
    assert genome('demo', bpm=120)['beat_frame'](30) == 15  # 2 beats per second at 120bpm, 30fps
    assert genome('demo', bpm=128)['beat_frame'](30) == 14


def test_varied_genome_avoids_recent_look(tmp_path, monkeypatch):
    hist = tmp_path / 'design_history.json'
    natural = genome('s0')
    recent = [{'palette': natural['palette'], 'card_template': natural['card_template']}]
    hist.write_text(json.dumps({'used': recent}))
    monkeypatch.setattr(design_genome, 'HISTORY', hist)
    spec = varied_genome('s0')
    assert (spec['palette']['accent'], spec['card_template']) != (natural['palette']['accent'], natural['card_template'])
    assert spec['reseed'] >= 1


def test_record_appends_and_bounds(tmp_path, monkeypatch):
    hist = tmp_path / 'design_history.json'
    monkeypatch.setattr(design_genome, 'HISTORY', hist)
    for i in range(70):
        record(genome('story-%d' % i))
    used = load_history()['used']
    assert len(used) == 60 and used[-1]['story'] == 'story-69'
