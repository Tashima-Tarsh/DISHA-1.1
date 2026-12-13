# DISHA-1.1 Evidence-Limited Execution Plan

## Overview

Use current main and actual AWS research state to validate existing trained models before any new promotion. First address the measured BBL deficiency and unverified candidate checkpoints. Do not recreate completed models or use synthetic evidence.

## Architecture Decisions

- Preserve all existing work in the original checkout and existing AWS artifacts.
- Execute immutable, isolated experiments on existing EC2 training infrastructure.
- Keep training, calibration and holdout chronology fixed; report match-cluster uncertainty.
- Treat models as research candidates until independent restoration and metric verification.
- No deployment, merge, IAM alteration or production model promotion without the required gate.

## Task List

### Phase 1: Evidence Recovery
- [x] Recover project instructions, upstream methodology and branch evidence.
- [x] Verify authenticated AWS environment and successful SSM execution.
- [x] Recover local and AWS model/training evidence and identify measured deficiencies.

### Phase 2: Bounded Scientific Experiments
- [ ] Restore/re-score leading ODI/T20 candidates and compute match-cluster uncertainty.
- [ ] Evaluate a small regularized BBL candidate on frozen chronological partitions.
- [ ] Record immutable experiment manifest, results and model inventory.

### Checkpoint: Scientific Verification
- [ ] Focused tests pass in trusted environment.
- [ ] Independent reviewer checks experiment code, split integrity and reported metrics.
- [ ] Only evidence-supported candidates advance; regressions remain rejected.

### Phase 3: Integration and Deployment (not authorized yet)
- [ ] Reconcile any accepted implementation through a controlled review.
- [ ] Verify deployed revision and production endpoints separately.

## Risks and Mitigations

| Risk | Mitigation |
|---|---|
| Model selection on repeated holdout | Report comparison scope, uncertainty and need for future confirmation; no automatic promotion. |
| Existing feature-generation leakage | Preserve artifact scope, explicitly flag and measure before any broad model reuse. |
| Missing AutoGluon runtime dependency | Resolve exact runtime mismatch before running ensemble restoration; do not install blindly. |
| Incorrect historical claims | Use current AWS artifacts and direct execution output, not earlier narrative status. |

## Open Questions

These are recorded as unverified, not silently resolved: competition-specific BBL model performance, production readiness, full fantasy calibration and complete real-time integration.
