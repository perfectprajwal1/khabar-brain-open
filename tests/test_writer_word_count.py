"""The writer is asked for the middle of the band and told to count before it returns (main 2026-12-12).

Three runs on a fully proven fact drafted 72 words while aiming at 78 and were refused at the 75 floor. The
band does not move here: the aim moves inside it, and the writer is told to count its own draft and state the
count, so an uncounted short draft is caught before the gate rather than by it.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import compact_story_prompts  # noqa: E402
import word_band  # noqa: E402


def _writer_prompt():
    """The writer prompt with a minimal research stub, which is what the model is actually given."""
    research = {'claims': [{'id': 'c1', 'text': 'Venus is the second planet from the Sun',
                            'sources': [{'url': 'https://science.nasa.gov/venus/venus-facts/',
                                         'quotes': ['Venus is the second planet from the Sun']}]}],
                'topic': 'Venus spins the opposite way from most planets'}
    return compact_story_prompts.writer(research, ['curious', 'surprised'])


def test_the_writer_is_told_to_count_before_returning():
    p = _writer_prompt()
    assert 'COUNT BEFORE YOU RETURN' in p
    assert 'under75' in p and 'over95' in p
    assert 'word_count' in p


def test_the_band_itself_is_untouched():
    assert word_band.band('en') == (75, 95)
    assert word_band.band('ne') == (65, 85)


def test_the_aim_leaves_room_for_the_undershoot_that_was_observed():
    # the writer landed six words under a 78 aim, so the aim has to sit far enough above the floor that the
    # same undershoot still clears it, and far enough below the Nepali ceiling that the re-voiced draft fits
    import re
    wf = (ROOT / '.github' / 'workflows' / 'khabar-brain-new-story-top.yml').read_text()
    aim = int(re.search(r"KB_WORD_TARGET: '(\d+)'", wf).group(1))
    lo, hi = word_band.band('en')
    assert lo < aim <= hi
    assert aim - 6 >= lo, 'the observed six-word undershoot must still land inside the band'
    assert aim + 1 <= word_band.band('ne')[1], 'the re-voiced draft must fit the Nepali ceiling'
