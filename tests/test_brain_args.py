"""The news pack is drafted in its own language; the reserve path keeps its English draft plus a re-voice.

Run 48935535479: brain.py was called with --lang en --post-lang ne on a Nepali news pack, so the writer drafted from
Nepali evidence under the English window and the English opening contract and died at M02 with 61 words against 78-95
and an opening that was not a spoken beat.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))

import brain_args


def test_a_news_pack_is_drafted_in_the_reel_language():
    args = brain_args.for_attempt('/tmp/a', 'news-1', 'assets/facts/news_pack.json', 'news', False, 'ne')
    assert args[args.index('--lang') + 1] == 'ne'
    assert '--post-lang' not in args            # no translation pass: the draft already is the reel
    assert args[args.index('--path') + 1] == 'news'
    assert args[args.index('--pack') + 1] == 'assets/facts/news_pack.json'


def test_the_reserve_path_is_unchanged():
    args = brain_args.for_attempt('/tmp/a', 'earthquake', '', 'reserve', False, 'ne')
    assert args[args.index('--lang') + 1] == 'en'
    assert args[args.index('--post-lang') + 1] == 'ne'
    assert '--pack' not in args


def test_script_only_and_english_still_work():
    assert '--no-voice' in brain_args.for_attempt('/tmp/a', 'f', 'p.json', 'news', True, 'ne')
    english = brain_args.for_attempt('/tmp/a', 'f', 'p.json', 'news', False, 'en')
    assert english[english.index('--lang') + 1] == 'en'
    assert '--post-lang' not in english         # a news reel in English needs no second language either
