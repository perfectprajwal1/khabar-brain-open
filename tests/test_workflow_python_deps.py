"""A workflow that runs a timeline-prep script must install Pillow first.

This is the #109 bug twice over. Run 48695619789 died at 'Prepare exact script timeline' with "Sticker clearance
needs Pillow and numpy: No module named 'PIL'", #109 fixed that in the top workflow, and run 48715903640 then
died with the identical error in the rebuild workflow, which had never installed it at all. A compile test
cannot see this: the script parses fine, it just cannot run in that job.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = sorted((ROOT / '.github' / 'workflows').glob('*.yml'))

# The timeline prep imports the sticker clearance probe, which imports Pillow. That is the documented failure
# (two runs, two workflows, the same "No module named 'PIL'"), so it is the script this test guards. Scripts that
# merely run in the same job (retime_icons.py is pure JSON) are not on this list: a static import check would be
# guessing, and the evidence here is the two failed runs.
NEEDS_PILLOW = ('scripts/new_story_top_prepare.py',)


def _lines(path):
    return path.read_text(encoding='utf-8').splitlines()


def _installs_pillow(lines, before):
    for line in lines[:before]:
        low = line.lower()
        if 'pip install' in low and 'pillow' in low:
            return True
    return False


def test_every_workflow_installs_pillow_before_a_prep_script():
    checked = 0
    for wf in WORKFLOWS:
        lines = _lines(wf)
        for script in NEEDS_PILLOW:
            for i, line in enumerate(lines):
                if script not in line or line.strip().startswith('#'):
                    continue
                checked += 1
                assert _installs_pillow(lines, i), (
                    '%s runs %s at line %d without installing Pillow first' % (wf.name, script, i + 1))
    assert checked >= 2, 'expected at least the top and rebuild workflows to run the timeline prep'


def test_the_rebuild_workflow_pins_a_python_the_runner_has():
    """The rebuild workflow had no setup-python step, so it used whatever python3 the image shipped."""
    text = (ROOT / '.github' / 'workflows' / 'khabar-brain-rebuild-top.yml').read_text(encoding='utf-8')
    assert re.search(r'actions/setup-python@v\d', text), 'rebuild workflow needs setup-python before pip install'
    assert 'new_story_top_prepare.py' in text


# A workflow that aligns words must pin PyAV. Run 48908272178 installed faster-whisper unpinned, pip resolved
# av 19, and the align step died with "open() got an unexpected keyword argument 'metadata_errors'" before it
# could read a single word, so the rebuild shipped the estimate and render_checks refused the reel again.
NEEDS_PYAV_PIN = 'scripts/align_words.py'


def test_a_workflow_that_aligns_words_pins_pyav():
    for wf in WORKFLOWS:
        text = wf.read_text(encoding='utf-8')
        if NEEDS_PYAV_PIN not in text:
            continue
        assert 'av==17.1.0' in text, f'{wf.name} runs align_words.py without pinning av==17.1.0'
        assert 'faster-whisper==1.2.1' in text, f'{wf.name} runs align_words.py without faster-whisper'
