"""The news/politics block is scoped per path and reads Nepali; the news publisher list is news-only.

pk's rule: the reserve path keeps refusing election and football, the news path is a news channel and the
block is wrong there by definition, and an English-only block is the worse bug because a Nepali claim about
an election slipped past a rule that only read English.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "validator"))

import fact_rules as fr


def _fact(claim, url="https://www.onlinekhabar.com/story", org="Onlinekhabar"):
    return {"topic": "t", "claim": claim,
            "sources": [{"org": org, "url": url, "quotes": [claim]}]}


PAGE = "x" * 600


def _pages(url="https://www.onlinekhabar.com/story"):
    return {url: {"status": "ok", "text": PAGE}}


def test_reserve_path_still_blocks_politics_and_sport():
    for claim in ("the election result was announced", "the minister resigned"):
        errs, _ = fr.check_fact(_fact(claim), _pages())
        assert any("news/politics/sport" in e for e in errs), (claim, errs)


def test_reserve_path_now_blocks_nepali_politics_too():
    errs, _ = fr.check_fact(_fact("निर्वाचनको नतिजा घोषणा भयो"), _pages())
    assert any("news/politics/sport" in e for e in errs), errs


def test_news_path_does_not_apply_the_block():
    for claim in ("the election result was announced", "निर्वाचनको नतिजा घोषणा भयो"):
        errs, _ = fr.check_fact(_fact(claim), _pages(), path="news")
        assert not any("news/politics/sport" in e for e in errs), (claim, errs)


def test_news_publishers_are_approved_on_the_news_path_only():
    for host in ("https://www.onlinekhabar.com/a", "https://www.setopati.com/b",
                 "https://kathmandupost.com/c"):
        assert fr.strong_source(host, path="news"), host
        assert not fr.strong_source(host), host  # reserve path unchanged


def test_every_other_rule_is_identical_on_both_paths():
    """A quote that is not in the page must fail the same way on both paths, and a number
    still needs two sources on both paths."""
    claim = "the bridge cost 500 million"
    url = "https://www.onlinekhabar.com/story"
    pages = {url: {"status": "ok", "text": PAGE}}
    fact = _fact(claim)
    reserve_errs, _ = fr.check_fact(fact, pages)
    news_errs, _ = fr.check_fact(fact, pages, path="news")
    shared = [e for e in reserve_errs if "news/politics" not in e and "strong source" not in e]
    assert shared, reserve_errs
    for e in shared:
        assert e in news_errs, (e, news_errs)
    assert any("needs 2 or more sources" in e for e in reserve_errs)
    assert any("needs 2 or more sources" in e for e in news_errs)


def test_approved_publisher_constant_carries_its_reason():
    """Every publisher carries a one-line reason, and the decision itself is dated in scripts/decisions.py."""
    for host, reason in fr.NEWS_APPROVED_PUBLISHERS.items():
        assert reason.strip(), host
    sys.path.insert(0, str(ROOT / "scripts"))
    import decisions
    assert decisions.NEWS_PUBLISHERS_2026_12_12 == fr.NEWS_APPROVED_PUBLISHERS


def test_env_decides_the_path_when_no_caller_passes_it(monkeypatch=None):
    """Every stage of a news run must agree: brain.py passed path='news' and the evidence stage did not, so the
    reserve's publisher list and the news/politics block judged a Nepali news claim (measured 2026-12-12)."""
    import os
    url = "https://www.onlinekhabar.com/story"
    fact = _fact("निर्वाचनको नतिजा घोषणा भयो")
    pages = {url: {"status": "ok", "text": PAGE}}
    os.environ.pop("KB_NEWS_PATH", None)
    assert any("news/politics" in e for e in fr.check_fact(fact, pages)[0])
    os.environ["KB_NEWS_PATH"] = "news"
    try:
        assert not any("news/politics" in e for e in fr.check_fact(fact, pages)[0])
    finally:
        os.environ.pop("KB_NEWS_PATH", None)
