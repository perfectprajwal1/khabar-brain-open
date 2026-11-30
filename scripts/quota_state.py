"""quota_state.json: which free providers are rate-limited, and until when
(pk 2026-11-26: 'it should not stop, it should not fail' - when a provider's free
limit is hit, mark it, skip it without burning calls, and say plainly when it resets).

Reset times: a 429 response with no usable reset header falls back to RESET_KIND:
'daily' providers are assumed reset at their next daily window (reported as a guess,
never treated as exact); 'unknown' is reported as unknown. We never invent times.
"""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _state_path():
    # read per call: tests isolate the file via KB_QUOTA_STATE, runs use the repo default
    return Path(os.environ.get('KB_QUOTA_STATE', ROOT / 'assets/facts/quota_state.json'))

RESET_KIND = {'gemini': 'daily', 'nvidia': 'daily', 'groq': 'daily'}


def _now():
    return datetime.now(timezone.utc)


def load():
    p = _state_path()
    if p.exists():
        return json.loads(p.read_text())
    return {'blocked': {}}


def save(state):
    _state_path().write_text(json.dumps(state, indent=2))


def is_blocked(provider):
    """Returns None when callable, else the blocked-until ISO string (or 'unknown')."""
    entry = load()['blocked'].get(provider)
    if not entry:
        return None
    until = entry.get('until')
    if until and until != 'unknown':
        try:
            if datetime.fromisoformat(until) <= _now():
                return None  # expired: provider may be callable again
        except ValueError:
            pass
    return until or 'unknown'


def mark(provider, until=None):
    """Mark a provider blocked. until: ISO string, or None to derive from RESET_KIND
    ('daily' -> next UTC midnight, labeled a guess; otherwise 'unknown')."""
    if until is None:
        if RESET_KIND.get(provider) == 'daily':
            until = (_now().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)).isoformat()
        else:
            until = 'unknown'
    state = load()
    state['blocked'][provider] = {'until': until, 'marked_at': _now().isoformat(),
                                  'kind': RESET_KIND.get(provider, 'unknown')}
    save(state)
    return until


def blocked_summary():
    """Human/plain summary for run reports: which providers are out and until when."""
    out = []
    for prov in ('gemini', 'nvidia', 'groq'):
        until = is_blocked(prov)
        if until:
            out.append('%s blocked until %s' % (prov, until))
    return out
