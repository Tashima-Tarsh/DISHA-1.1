# Plan: Complete the 50-scenario evidence layer

Base: `a975f3d` plus the existing local, fully tested rank-objective and
28+2-scenario work. Preserve those changes; no destructive reset, AWS writes,
deployment, retraining, contest entry or model promotion.

1. Add a validated `scenario_evidence` input to `evaluate_match`, separate from
   raw simulator ledgers. Require source provenance and exact per-scenario input
   contracts. Missing/invalid evidence leaves the scenario unavailable, never a
   negative observation or invented player/condition fact.
2. Implement the remaining 21 scenarios using explicit tactical, role, condition,
   ball-tracking, handedness, DLS and boundary evidence. Evaluate both team
   directions wherever applicable and preserve composable labels.
3. Test every newly mapped scenario with a controlled real replay-backed ledger;
   include negative and incomplete-evidence checks. Keep simulator assumptions
   distinct from independently supplied observations.
4. Update the evidence documentation, run focused then full Python suites, inspect
   the final diff for secrets, and distinguish local/tested from deployed/calibrated.

Acceptance checks:
- All 50 IDs are conditionally executable; no `UNMAPPED` bucket remains for
  supplied evidence. Without the corresponding evidence, the exact scenario is
  reported unavailable with the required input field.
- Every newly mapped scenario has at least one positive test and invalid evidence
  fails closed. Existing 28+2 labels, forecasts and optimizer behavior do not change.
- DLS arithmetic uses the supplied revised target/resources and does not claim an
  ICC DLS table was fitted. Tactical deltas compare expected and actual allocations;
  they are not inferred from generic bowling or batting outcomes.
- Full Python suite passes and no model artifact, optimizer selection or AWS state
  is modified.

## Completion record

- All 50 scenario IDs have conditional evaluators; 21 new source-evidence paths
  were added with source provenance, fail-closed validation and replay checks.
- 17 focused scenario/evidence tests passed, including positive coverage for every
  new scenario and negative cases for missing/contradictory/nonfinite evidence.
- Full Python suite passed; 4 existing conditional skips remained. Frontend
  TypeScript, 12 contract tests, lint and production build passed. Two existing
  React effect warnings remained unchanged.
- CI-only edge-family and fixture-snapshot tests and wheel build passed.
- Runtime packaging will be verified from the committed immutable revision before
  PR creation. No AWS credentials or deployment are used for that build.
- GitHub branch, draft PR and remote CI are release/publication actions explicitly
  authorized by the operator. They do not imply model promotion or calibration.
