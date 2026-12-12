"""The Nepali freeze keeps approved copy verbatim and never hands it to another reel.

Run 48936719185: the Gatlhung tin-roofs reel came out of the talking pass as the approved electricity-prices script,
because the freeze matched approved lines BY LINE NUMBER. The semantic review then checked one script's lines against
another's, and M02 stopped the run with "Line-by-line semantic review incomplete or rejected for numerical lines".
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))

import talking_pass_ne

APPROVED = {'1': 'नेपालमा बिजुलीको मूल्य बर्सेनि किन बढ्छ?',
            '2': 'आज म तपाईंलाई बिजुलीको यो नियम बुझाउँछु।'}


class _Stub:
    """The rewrite is not what this test is about, so only the freeze/merge logic runs: the "model" hands every
    unapproved line back unchanged."""

    def __enter__(self):
        self.saved = talking_pass_ne._talk_subset

        def stub(lines, run, **kw):
            return ([dict(l) for l in lines],
                    [{'n': l['n'], 'kept': 'rewritten', 'reason': 'stub', 'text': l['text']} for l in lines])
        talking_pass_ne._talk_subset = stub
        return self

    def __exit__(self, *exc):
        talking_pass_ne._talk_subset = self.saved
        return False


def _run(role, prompt, temperature=0.5, **kw):
    raise AssertionError('the stub must never call the model')


def test_another_reel_does_not_inherit_the_approved_script():
    reel = [{'n': 1, 'text': 'गत्लाङ गाउँको पुरानो पहिचान किन हराउँदै छ?'},
            {'n': 2, 'text': 'भूकम्पपछि गाउँका काठे घरहरू जस्तापाताका छानाले बदलिए।'}]
    with _Stub():
        out, report = talking_pass_ne.talk(reel, _run, approved=APPROVED)
    assert [l['text'] for l in out] == [l['text'] for l in reel]
    assert all(r['kept'] != 'frozen' for r in report)


def test_the_approved_line_itself_is_still_frozen_word_for_word():
    reel = [{'n': 1, 'text': APPROVED['1']}, {'n': 2, 'text': 'केही नयाँ लाइन आयो। अर्को नयाँ कुरा पनि आयो।'}]
    with _Stub():
        out, report = talking_pass_ne.talk(reel, _run, approved=APPROVED)
    assert out[0]['text'] == APPROVED['1']
    assert report[0]['kept'] == 'frozen'
    assert out[1]['text'] == reel[1]['text']


def test_matching_ignores_whitespace_and_end_punctuation():
    reel = [{'n': 1, 'text': '  ' + APPROVED['1'].rstrip('?') + ' ?  '}]
    with _Stub():
        out, report = talking_pass_ne.talk(reel, _run, approved=APPROVED)
    assert out[0]['text'] == APPROVED['1'] and report[0]['kept'] == 'frozen'
