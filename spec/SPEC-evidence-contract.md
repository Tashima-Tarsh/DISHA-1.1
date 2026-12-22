# Spec: Fantasy Evidence Contract — V1

## Objective

Create a small, reusable contract for auditable fantasy contest evidence. It must distinguish observed evidence, caller-attested claims, inferred data and simulated fields; reject missing identities, nonfinite numbers and unverified claims of authenticity; and never manufacture contest facts.

User outcome: two locked teams can be preserved with their exact XI/C/VC and scoring rules, while missing contest IDs, entry IDs and lock timestamps remain explicitly unresolved.

## Tech Stack

- Python >=3.10
- Standard library `dataclasses`, `datetime`, `decimal`, `hashlib`, `json`, `re`
- Existing `gl_engine.intelligence.research_records` for canonical JSON and immutable S3 persistence
- Existing `gl_engine.intelligence.contest_outcome` for completed-result arithmetic where its existing Dream11 contract applies
- Pytest via the repository configuration

## Commands

Focused test:

```bash
python -m pytest intelligence_tests/test_fantasy_evidence.py -q
```

Related regression tests:

```bash
python -m pytest intelligence_tests/test_contest_outcome.py intelligence_tests/test_contest_probability_runtime.py intelligence_tests/test_fixture_snapshots.py -q
```

Full suite:

```bash
python -m pytest -q
```

No build, dependency installation, deployment or production migration is required for this V1.

## Project Structure

- `gl_engine/intelligence/fantasy_evidence.py`: small evidence contract and canonical record preparation
- `intelligence_tests/test_fantasy_evidence.py`: unit and in-memory persistence tests
- `spec/capability-map.md`: module boundaries and build order
- `spec/SPEC-evidence-contract.md`: this specification
- `tasks/plan.md`: implementation plan, after spec approval
- `docs/evidence/`: example caller-attested input, clearly not an authenticated contest export

## Code Style

Use existing repository conventions: compact functions, explicit `ValueError` at trust boundaries, finite Decimal values for points, canonical JSON through `research_records.canonical`, and no new dependency.

```python
def team_record(evidence, *, recorded_at):
    payload = validate_team_evidence(evidence)
    if payload["attestation_status"] != "CALLER_ATTESTED":
        raise ValueError("Caller-attested evidence required")
    return {"kind": "team", "recorded_at": recorded_at, "report": payload}
```

## Testing Strategy

Write failing tests before implementation. Test:

1. Accept exact two-team caller-attested evidence with explicit missing IDs/lock timestamp.
2. Reject missing player IDs, wrong player count, duplicate players, C=VC, invalid multipliers and nonfinite percentages.
3. Reject false claims of independently verified XI, contest, lock or leaderboard.
4. Verify exact total-score arithmetic `sum(base) + captain + 0.5 * vice_captain` using Decimal.
5. Verify rank `1 + strictly higher scores` and tie counts without treating ties as sole first.
6. Verify immutable repeated save is idempotent and changed evidence creates a different record ID.
7. Require reconciliation to use a loaded immutable team record and bind result match, platform, contest and target entry identity; reject raw post-result team substitution.
8. Require a result after any known contest lock and reject saved records created at/after that lock.
9. Reject malformed nested inputs, JSON-incompatible numeric values and contradictory unresolved metadata.
10. Verify synthetic inputs are never marked calibrated, independently verified or guaranteed.

Tests are deterministic, in-memory and do not call AWS or a real contest platform.

## Boundaries

- Always: preserve displayed player IDs/roles/credits/C/VC exactly; mark unresolved metadata; test before commits; keep production model and infrastructure unchanged.
- Ask first: new runtime routes, API contract changes, deployment, external data capture, changing model bindings, any paid entry/payment action, or promotion to production.
- Never do: fabricate contest IDs, entry IDs, lock/result timestamps, confirmed XI, ownership, actual points, leaderboard rows or source authentication; alter past forecasts after seeing results; claim calibrated rank probability or guaranteed outcome.

## Success Criteria

- A single evidence contract can validate both locked team candidates with all 11 unique IDs and distinct C/VC.
- Missing contest metadata is represented as unresolved rather than filled with placeholders.
- Immutable team evidence can be saved and loaded in memory without mutation.
- Completed-result arithmetic is correct for rank, ties and C/VC multipliers under the explicitly supplied 2x/1.5x profile.
- All focused and related tests pass, and the full suite has no new failures.
- Final report lists missing metadata and explicitly says no actual contest calibration is established.

## Out of Scope (Deferred)

- Authenticated browser/OCR capture and source authentication
- Player-model retraining and advanced correlation models
- Opponent joint-lineup calibration and rank-probability calibration
- Production API routes, frontend changes, deployment and model promotion
- Actual contest entries, payments or wallet operations

## Open Questions

- Exact Hero11 scoring-rule version and role/credit rule source for this contest
- Contest ID and both entry IDs
- Exact contest lock timestamp and final entry count
- Final leaderboard and actual player points after settlement
