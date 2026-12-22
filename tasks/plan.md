# Plan: Fantasy Evidence Contract V1

1. Add focused failing tests for exact evidence validation, immutable persistence and result arithmetic.
2. Implement `gl_engine/intelligence/fantasy_evidence.py` using the standard library and existing record/scoring helpers.
3. Add the two caller-attested locked-team evidence documents without contest/entry IDs or lock timestamps.
4. Run focused tests, related reconciliation tests and the full suite; review the final diff.

Verification checkpoints:

- Tests must fail before the new module exists.
- Missing metadata stays `null`; no pre-lock authenticity is inferred from a current save timestamp.
- Repeated identical saves are idempotent; changed evidence creates a new ID.
- Actual result arithmetic never mutates the frozen team evidence and does not imply calibration.
- No AWS writes, deployment, model change or contest action.
