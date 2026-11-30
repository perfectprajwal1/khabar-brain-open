"""Design genome: every run gets a distinct but reproducible design spec
(pk 2026-11-26: 'auto grow everytime new design', 'it should not stop').

The spec is seeded by the story id, so a given story always renders the same
look (reproducible, testable), while different stories get different looks.
All choices come from fixed allowlists inside the KM brand family - the genome
can vary the design, never break the brand. Deterministic, no model, no network.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HISTORY = ROOT / 'assets/facts/design_history.json'

# KM brand family: dark base, one accent, display face. Variants stay on-brand.
PALETTES = [
    {'bg': '#0B0E14', 'ink': '#F5F7FA', 'accent': '#FF5A1F'},
    {'bg': '#0D1117', 'ink': '#F0F6FC', 'accent': '#2FB8A8'},
    {'bg': '#10131A', 'ink': '#FAFAF7', 'accent': '#FFC53D'},
    {'bg': '#0A0F0D', 'ink': '#F2F7F4', 'accent': '#7C5CFF'},
    {'bg': '#120D14', 'ink': '#F8F5FA', 'accent': '#FF4D6D'},
    {'bg': '#0B1210', 'ink': '#F4F8F5', 'accent': '#38BDF8'},
]
FONTS = ['Archivo Black', 'Space Grotesk', 'Sora', 'Bricolage Grotesque', 'Clash Display']
CARD_TEMPLATES = ['counter', 'gauge', 'table', 'checklist', 'envelope', 'compare_bars']
MOTION = [
    {'stagger_ms': 80, 'entrance': 'ease-out-long', 'exit_ratio': 0.45},
    {'stagger_ms': 60, 'entrance': 'ease-out-back', 'exit_ratio': 0.40},
    {'stagger_ms': 110, 'entrance': 'ease-out-cubic', 'exit_ratio': 0.50},
    {'stagger_ms': 90, 'entrance': 'spring-soft', 'exit_ratio': 0.42},
]


def _seed(story_id, salt):
    return int(hashlib.sha256(('%s|%s' % (story_id, salt)).encode()).hexdigest()[:12], 16)


def genome(story_id, bpm=120):
    """Deterministic design spec for one story."""
    return {
        'story': story_id,
        'palette': PALETTES[_seed(story_id, 'palette') % len(PALETTES)],
        'font': FONTS[_seed(story_id, 'font') % len(FONTS)],
        'card_template': CARD_TEMPLATES[_seed(story_id, 'card') % len(CARD_TEMPLATES)],
        'motion': MOTION[_seed(story_id, 'motion') % len(MOTION)],
        'bpm': bpm,
        # beat grid: cut on beats, change layout on bars (vanja.io craft rules)
        'beat_frame': lambda fps: round(fps * 60 / bpm),
    }


def load_history():
    if HISTORY.exists():
        return json.loads(HISTORY.read_text())
    return {'used': []}


def varied_genome(story_id, bpm=120, avoid_recent=5):
    """Genome for story_id, re-seeded until palette+card differ from the last
    `avoid_recent` recorded specs, so back-to-back reels never look alike."""
    history = load_history()
    recent = history['used'][-avoid_recent:]
    recent_keys = {(u.get('palette', {}).get('accent'), u.get('card_template')) for u in recent}
    candidate = genome(story_id, bpm)
    salt = 0
    while (candidate['palette']['accent'], candidate['card_template']) in recent_keys and salt < 20:
        salt += 1
        candidate = genome('%s#%d' % (story_id, salt), bpm)
    candidate['reseed'] = salt
    candidate.pop('beat_frame', None)
    candidate['beat_divisor'] = 1  # layout changes on bars = 4 beats
    return candidate


def record(spec):
    """Append a used spec (bounded history). Called after a successful render."""
    history = load_history()
    history['used'].append({k: v for k, v in spec.items() if k in ('story', 'palette', 'font', 'card_template', 'motion', 'bpm')})
    history['used'] = history['used'][-60:]
    HISTORY.write_text(json.dumps(history, indent=2))


if __name__ == '__main__':
    import sys
    print(json.dumps(varied_genome(sys.argv[1] if len(sys.argv) > 1 else 'demo'), indent=2))
