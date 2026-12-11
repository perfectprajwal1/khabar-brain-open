"""Guards on the shipped card panel's motion and sound rules.

These read dev/thunder-top/KhabarTopPanel.tsx as source, because the panel is TSX rendered by Remotion and this
repo has no JS test runner. That is weaker than executing it (the render evidence lives in the review package),
but it catches the two failure modes that actually cost runs: an sfx asset the render needs but git does not
carry, and a rule silently re-tied to the card's middle.

pk 2026-12-11 via main.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

PANEL = Path("dev/thunder-top/KhabarTopPanel.tsx")


def _src() -> str:
    return PANEL.read_text(encoding="utf-8")


def test_every_sfx_the_panel_plays_is_tracked_in_git():
    """public/sfx/*.wav is gitignored and only some workflows bake them.

    The ThunderTop render never ran scripts/make_sfx.py, so a referenced wav that is not committed makes the
    render fail on a missing static asset. Anything staticFile('sfx/...') names must be in the index.
    """
    names = sorted(set(re.findall(r"sfx/[A-Za-z0-9_]+\.wav", _src())))
    assert names, "panel no longer references any sfx asset"
    tracked = subprocess.run(
        ["git", "ls-files", *[f"public/{n}" for n in names]],
        capture_output=True, text=True, check=True,
    ).stdout.split()
    missing = [n for n in names if f"public/{n}" not in tracked]
    assert not missing, f"panel plays assets git does not carry: {missing}"


def test_text_card_rule_fires_after_the_word_build_not_at_mid():
    src = _src()
    # the bare (text) branch draws the rule from ruleP, not from the generic mid-card pulse
    bare = src.split("if (bare) return", 1)[1].split("// Shrink long titles", 1)[0]
    assert "ruleP" in bare, "text card no longer draws its rule from ruleP"
    assert "midP" not in bare, "text card rule is tied to the mid-card pulse again"


def test_text_card_rule_is_dropped_when_the_build_runs_late():
    src = _src()
    body = src.split("function ruleProgress", 1)[1].split("\n}", 1)[0]
    assert "0.8" in body, "the 80% drop rule is gone"
    assert "RULE_DELAY" in body and "RULE_FRAMES" in body
    # a rule that cannot finish inside the card is dropped, not shown half drawn
    assert "at + RULE_FRAMES > live" in body


def test_tick_only_marks_where_information_lands():
    src = _src()
    m = re.search(r"const TICKS = new Set\(\[([^\]]*)\]\)", src)
    assert m, "TICKS set is gone"
    kinds = set(re.findall(r"'([a-z_]+)'", m.group(1)))
    assert kinds == {"compare", "source"}, f"tick kinds changed: {sorted(kinds)}"
    assert "metric" not in kinds, "the metric pulse is not new information and must not tick"


def test_card_landing_rotates_between_distinct_takes():
    src = _src()
    m = re.search(r"const SWIPES = \[([^\]]*)\]", src)
    assert m, "SWIPES list is gone"
    files = re.findall(r"'sfx/([A-Za-z0-9_]+)\.wav'", m.group(1))
    assert len(files) >= 2, "a single swipe on every landing is what sounded like a loop"
    assert len(set(files)) == len(files)


def test_second_event_is_conditional_on_a_long_card_only():
    """The one-event-per-card rule has exactly one documented exception.

    A card longer than ~174 frames gets a 12-frame second event at 80%; shorter cards keep one event. If the
    threshold ever drops, every card starts moving twice, which is the busy look this pass was fixing.
    """
    src = _src()
    m = re.search(r"const LATE_MIN_FRAMES = (\d+);", src)
    assert m and int(m.group(1)) == 174, "the long-card threshold changed"
    assert re.search(r"const LATE_FRAMES = 12;", src), "the second event is no longer 12 frames"
    assert "live > LATE_MIN_FRAMES" in src, "the second event is no longer conditional"
    assert re.search(r"const lateAt = Math\.round\(live \* 0\.80\)", src), "the second event moved off 80%"
    # it must not shift the headline when it appears
    block = src.split("lateP > 0 &&", 1)[1].split("/>", 1)[0]
    assert "position: 'absolute'" in block, "the second event is in flow, so the headline shifts when it lands"


def test_no_card_is_flat_maroon():
    """pk 2026-12-11 via main: the paper texture and the brand rail sit under every card, always on."""
    src = _src()
    assert "paper_v9.png" in src, "the paper texture layer is gone"
    assert re.search(r"opacity: 0\.1[0-9], mixBlendMode: 'screen'", src), "the texture layer lost its blend/opacity"
    assert re.search(r"width: 8, background: BRAND_RED", src), "the brand rail is gone"


def test_a_text_card_fills_the_width_instead_of_one_short_line():
    src = _src()
    bare = src.split("if (bare) return", 1)[1].split("// Shrink long titles", 1)[0]
    assert "fillHeadlineSize" in bare, "the text card is back to the small headline sizes"
    fit = (PANEL.parent / "headline-fit.ts").read_text(encoding="utf-8")
    assert "export function fillHeadlineSize" in fit
    assert "FILL_MAX_SIZE = 168" in fit
