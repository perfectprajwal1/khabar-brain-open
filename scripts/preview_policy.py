"""Owner-selected private-preview policy. Never enables posting or hides weak checks."""
import os

def enabled(): return os.environ.get('KB_PRIVATE_PREVIEW') == '1'

def split(errors, *, numeric=False, context='format'):
    if not enabled(): return list(errors), []
    hard, warnings = [], []
    for e in errors:
        low=e.lower()
        if context=='evidence':
            keep = numeric and not any(x in low for x in ('share an owner','same organisation','near-identical wording'))
            # Fabricated quotes and unavailable sources remain explicit provenance failures.
            keep = keep or any(x in low for x in ('unverified','quote not found','new url outside'))
        else:
            keep = not any(x in low for x in ('words','lines','opening','hook score','hook is longer','filler','engagement','near-duplicate','semantic review','hook marked misleading'))
        (hard if keep else warnings).append(e)
    return hard, ['PRIVATE PREVIEW REVIEW: '+e for e in warnings]
