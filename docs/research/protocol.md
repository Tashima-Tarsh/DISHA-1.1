# DISHA-1.1 Autoresearch Controller

Objective: improve cricket prediction using the smallest experiment that addresses a measured deficiency. Reuse existing models and data; never fabricate evidence or promote on unit tests alone.

## Operational policy

The Grand League engine is not gated on independent scientific certification or a fixed match quota. Run legal matchday lineups against available verified inputs, target rank one and then top five in modeled contest scenarios, and retain measured performance without promising contest outcomes. The protocol below governs optional model comparisons, not operational permission.

## Protocol

1. Recover the current incumbent, its dataset digest and its unchanged chronological evaluation.
2. Change one bounded component per experiment. Fit only on training rows; tune calibration only on calibration rows.
3. Keep an untouched future holdout for final confirmation. A comparison holdout is not a fresh production certification.
4. Record every attempt, including setup failures, regressions and unverified candidates.
5. Use delivery log loss, multiclass Brier, transparent frequency baselines, match-cluster confidence intervals, latency and resource costs as appropriate.
6. Do not replace production or incumbent artifacts automatically. Require independent code/result review and deployment verification.
7. Never treat reference kernels, synthetic scenarios, narrative rank claims or simulator-only scores as real contest evidence.

## Current frozen baselines

- BBL incumbent: log loss 1.6517478544212887; Brier 0.7533107867756494; baseline log loss 1.6467048338819532.
- T20 AutoGluon: log loss 1.506648302078247; Brier 0.7067899107933044; baseline 1.6140965597449564.
- ODI AutoGluon: log loss 1.2717783451080322; Brier 0.6191042065620422; baseline 1.3465013012963267.

## Experiment state

- `bbl_regularization_20261213_v4`: completed frozen comparison; C=0.01 improved holdout log loss to 1.6244143483091762. Not promoted. Next valid confirmation requires untouched future matches.
- `candidate_restoration_20261213_v3`: existing T20 and ODI ensembles restored and metrics reproduced. Not production-certified.

## Next bounded priorities

1. Restore/check the remaining gradient-boosting and neural artifacts only if they can change the incumbent comparison; do not repeat the completed ensemble training.
2. Validate a future untouched BBL partition before promoting C=0.01; preserve incumbent rollback.
3. Correct training Lambda dependency packaging and verify a read-only/dry-run path before any scheduled retraining.
4. Extend the same protocol to real-time match lifecycle and full-match metrics only after prediction foundations are measured.

## Stop conditions

No new architecture merely because it is available. Stop when the evidence is unchanged, compute/cost is unjustified, or an untouched evaluation contradicts promotion.
