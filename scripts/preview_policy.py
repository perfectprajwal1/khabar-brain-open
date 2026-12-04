"""Owner-selected private-preview policy. Never enables posting or hides weak checks.

pk's standing rule: a failed check never uploads. GLM's 2026-12-04 audit (relayed by main)
found KB_PRIVATE_PREVIEW=1 on the auto-posting workflows downgrading evidence failures
(one-source, shared owner, near-identical wording) to warnings that still posted. Two fixes:
evidence-context errors are now ALWAYS hard, on every path, preview mode or not; and the
posting-chain workflows no longer set the flag at all (script-test keeps it for inspection).
Format-context checks keep their preview behavior for test/inspection runs only."""
import os

def enabled(): return os.environ.get('KB_PRIVATE_PREVIEW') == '1'

def split(errors, *, numeric=False, context='format'):
    if context == 'evidence':
        return list(errors), []   # truth checks are never warnings (pk: a failed check never uploads)
    if not enabled(): return list(errors), []
    hard, warnings = [], []
    for e in errors:
        low=e.lower()
        keep = not any(x in low for x in ('words','lines','opening','hook score','hook is longer','filler','engagement','near-duplicate','semantic review','hook marked misleading'))
        (hard if keep else warnings).append(e)
    return hard, ['PRIVATE PREVIEW REVIEW: '+e for e in warnings]
