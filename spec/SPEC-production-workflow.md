# Spec Delta: Production Rank-1-Targeted Workflow V1

Status: proposed

## Objective

Provide one operational workflow for conditional, player-level, rank-1-targeted fantasy lineup construction. It must reject invalid contest rules, identities and participants before optimization; expose new-player uncertainty; and report conditional forecasts without presenting them as guaranteed or independently calibrated contest outcomes.

User outcome: IND v SL can be evaluated under the caller-clarified **82–83.5 credit interval**, while the earlier **89.5-credit XI is rejected** and valid conditional alternatives remain possible.

## Current behavior

- `universal_matchday` produces ledger-audited joint player scores from explicit XIs and dated scoring profiles.
- `bbl_gl_joint` optimizes XI/C/VC on proposal/selection/audit samples under caller-supplied rules and ownership.
- `generated_contest` can create a modeled field and exact-size rank arithmetic when ownership is complete.
- `fantasy_evidence` preserves caller-attested team evidence and reconciles actual results without authenticating them.
- There is no shared gate proving that a forecast's rules, participants, cold-start status and output claims are valid before these components are composed.
- A structurally valid but over-budget XI was previously presented without a confirmed match-specific budget.

## New behavior

1. Add `gl_engine/intelligence/production_workflow.py` with small explicit contracts for:
   - match-specific roster rules and finite decimal credit intervals;
   - player identity, side, role, eligibility and evidence status;
   - conditional versus final-participant readiness;
   - candidate validation and omission/cold-start reporting.
2. `evaluate_forecast_input` returns:
   - `CONDITIONAL_SQUAD_FORECAST` for explicitly unconfirmed pre-toss squads;
   - `READY_FOR_CONDITIONAL_LINEUP` only when all eligible participants and exact rules are supplied;
   - `BLOCKED_PARTICIPANT_EVIDENCE` for missing/contradictory inputs.
   It never returns `CERTIFIED`, `GUARANTEED` or `CALIBRATED`.
3. `validate_candidate` enforces 11 unique participants, eligible identity evidence, role/side limits, credit interval and distinct C/VC. It never accepts a nonparticipant merely because it was present in a hypothetical scenario.
4. `build_forecast_report` composes the existing audited joint-sample and joint-optimizer outputs into one report with:
   - primary and alternative rank-1-targeted candidates;
   - player means and scenario quantiles;
   - cold-start and omission sensitivity;
   - exact rule/provenance and model checksum fields;
   - `actual_contest_rank_calibrated=false` and no guarantee.
5. Rank-targeted optimization remains conditional unless a real, timestamped opponent field exists. Modeled field frequencies must remain explicitly model-generated and uncalibrated.
6. Result reconciliation continues to use the existing immutable evidence contract; no retrospective forecast rewriting.

## Tech Stack

- Python >=3.10
- Standard library `dataclasses`, `decimal`, `hashlib`, `json`, `re`
- Existing `gl_engine.intelligence.universal_matchday`, `bbl_gl_joint`, `generated_contest`, `fantasy_evidence`
- Pytest via existing repository configuration
- No new dependency or model binding change

## Commands

Focused failing tests:

```bash
python -m pytest intelligence_tests/test_production_workflow.py -q
```

Related regression tests:

```bash
python -m pytest intelligence_tests/test_bbl_gl_joint.py intelligence_tests/test_fantasy_evidence.py intelligence_tests/test_universal_matchday.py -q
```

Full suite:

```bash
python -m pytest -q
```

No deployment, production model promotion, AWS evidence write, contest entry or payment action is part of this V1 implementation. A later deployment requires explicit approval and separate smoke/rollback verification.

## Project Structure

- `gl_engine/intelligence/production_workflow.py`: input/readiness/candidate contracts and report composition
- `intelligence_tests/test_production_workflow.py`: deterministic contract and integration tests
- `spec/capability-map.md`: adds `production-workflow` after `evidence-contract`, before `forecast-registry`
- `spec/SPEC-production-workflow.md`: this specification
- `tasks/plan.md`: implementation checkpoints
- `scripts/evaluate_production_workflow.py`: optional CLI to evaluate supplied scenario artifacts without external calls

## Code Style

Use existing compact module conventions, finite `Decimal` credit arithmetic, explicit `ValueError` at trust boundaries, canonical JSON-friendly output and caller/source provenance on every player and rule.

```python
def validate_candidate(candidate, *, pool, rules, final_participants):
    player_ids = tuple(candidate["player_ids"])
    if len(player_ids) != len(set(player_ids)) or len(player_ids) != 11:
        raise ValueError("Eleven unique players required")
    credits = credit_sum(player_ids, pool)
    if not rules.minimum <= credits <= rules.maximum:
        raise ValueError("Candidate outside match credit interval")
```

## Testing Strategy

Write failing tests before implementation:

1. Reject the earlier 89.5-credit IND–SL candidate under an 82–83.5 interval.
2. Accept a valid 83.5 conditional XI with distinct C/VC and all four role groups.
3. Reject duplicate/unknown/noneligible players, invalid role/side constraints and C=VC.
4. Reject nonfinite credits, inverted intervals and universal legacy rules silently substituted for match-specific evidence.
5. Pre-toss squad forecasts remain conditional; a final lineup cannot select a player omitted from the final participants.
6. Vaibhav's scorecard identity is preserved; Prabhsimran remains provider-only cold start; no unrelated history is substituted.
7. Report player means/quantiles, cold-start omissions and model/scenario provenance without a rank guarantee.
8. Exact C=2x/VC=1.5x arithmetic and proposal/selection/audit separation are preserved by the reused optimizer.
9. Modeled contest rank frequencies are labeled synthetic and uncalibrated; no observed 400,000-entry field is invented.
10. Input/report serialization is deterministic and contains no secrets.

## Boundaries

- Always: match-specific rules, caller/source provenance, explicit uncertainty, tests before commits, immutable forecast evidence and unchanged production model configuration.
- Ask first: runtime routes, frontend changes, deployment, external data capture, model promotion, new infrastructure, entry/payment action.
- Never do: present probable XIs as confirmed, fabricate ownership/actual results/leaderboards, silently reuse another match's budget, substitute unrelated player histories, promise rank 1–5 or 100% accuracy, or relabel research forecasts as independently calibrated.

## Success Criteria

- Invalid over-budget and nonparticipant teams fail before optimization.
- A valid conditional 83.5 XI can be reported with joint player forecasts and explicit omission/cold-start risk.
- Rank-targeted selection uses the existing joint audit protocol, not average points alone or low ownership alone.
- Existing evidence/scoring/optimizer tests and the full suite show no new failures.
- Reported operational status is separate from predictive qualification: `ENGINE_OPERATIONAL` is allowed only after checks; no `CERTIFIED`/`CALIBRATED` claim is emitted.
- IND–SL usefulness is demonstrated on supplied scenario artifacts, and limitations are stated exactly rather than converted into a false accuracy score.

## Out of Scope (Deferred)

- New model training or production model promotion
- Official HERO11 rule authentication/browser capture
- Actual 400,000-entry leaderboard acquisition and contest-rank calibration
- Automatic contest entry, payment, wallet operations
- Frontend redesign or public API changes
- Deployment and production migration, pending explicit approval after verification

## Open Questions

- User-configured HERO11 instance uses the reviewed Dream11 scorer; observed IND–SL roles, credits and actual contest evidence remain separate inputs
- Current captain and vice-captain ownership
- Final playing XIs, toss and lock timestamp
- Actual contest field and completed leaderboard for prospective evaluation
