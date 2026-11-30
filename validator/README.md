# Validator placeholder

The validator is intentionally not implemented. It must not be treated as a pass or a quality check.

Planned checks include:
- Every factual claim maps to its research ledger entries and meets the agreed evidence bar.
- Missing, stale, conflicting, or unverifiable evidence blocks the draft.
- The draft stays within the selected useful-digital-skills lane and does not make unsupported trend claims.
- The hook is supported and not misleading.
- Each icon or external visual has a recorded source and applicable license.

Until those checks are implemented and tested, `validate_draft.py` raises `NotImplementedError` rather than approving any content.
