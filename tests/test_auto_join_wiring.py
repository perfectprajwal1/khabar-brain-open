"""A green build starts its own join, and nothing about the one-GPU-job locks changes (main 2026-12-12).

pk: "Make it automatic so you don't have to do anything". The seam was a person dispatching the join after a green
build off main, because the in-workflow join step is conditioned on ref == main. These tests read the workflow files
so a later edit cannot quietly reopen that seam or weaken the locks.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / '.github/workflows'


def _text(name):
    return (WF / name).read_text(encoding='utf-8')


def test_a_green_build_triggers_the_join_with_no_person():
    s = _text('khabar-brain-auto-join.yml')
    assert 'workflow_run:' in s
    assert 'workflows: ["New story autonomous CPU top preview"]' in s
    assert "types: [completed]" in s
    assert "conclusion == 'success'" in s


def test_the_join_is_dispatched_from_main_so_the_ref_condition_holds():
    s = _text('khabar-brain-auto-join.yml')
    assert 'gh workflow run khabar-brain-join-test.yml' in s
    assert '--ref main' in s
    # the run id comes from the build that just finished, never a guessed id
    assert 'source_run="$TOP_RUN"' in s


def test_one_gpu_job_at_a_time_is_still_guarded():
    s = _text('khabar-brain-auto-join.yml')
    assert 'auto_post.json' in s                      # auto off means no GPU job
    assert '--status in_progress --status queued' in s  # never a second join
    assert 'a join already exists after build' in s    # never the same build twice


def test_the_collector_net_covers_a_build_on_any_branch():
    """The seam itself: the safety net looked only at main, so a green news-reel build was never joined."""
    s = _text('khabar-brain-auto-collect.yml')
    line = [l for l in s.splitlines() if 'khabar-brain-new-story-top.yml' in l and 'gh run list' in l]
    assert line, 'the top-run safety net line is gone'
    assert '--branch main' not in line[0], 'the safety net is restricted to main again'
    assert '--ref main' in s
