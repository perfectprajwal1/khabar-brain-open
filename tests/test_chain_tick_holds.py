"""A dated hold keeps one slot dark without turning auto-post off (main 2026-12-11)."""
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import chain_tick  # noqa: E402

UTC = datetime.timezone.utc


def _at(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))


def test_a_held_slot_is_skipped_when_arming_the_next_target(monkeypatch):
    held = _at('2026-12-11T14:15:00Z')
    monkeypatch.setattr(chain_tick, '_holds', lambda: [held])
    now = _at('2026-12-11T09:00:00Z')          # 14:45 NPT, before the 20:00 NPT slot
    target = chain_tick.next_target(now, ['07:30', '16:00', '20:00'])
    assert target != held - datetime.timedelta(minutes=chain_tick.LEAD_MIN)
    assert target > now


def test_slot_held_matches_the_exact_instant_and_nothing_else():
    held = [_at('2026-12-11T14:15:00Z')]
    assert chain_tick.slot_held(_at('2026-12-11T14:15:00Z'), held)
    assert not chain_tick.slot_held(_at('2026-12-12T14:15:00Z'), held)


def test_the_shipped_config_parses():
    cfg = json.loads((Path(chain_tick.CONFIG)).read_text())
    assert isinstance(cfg.get('hold_slots', []), list)
