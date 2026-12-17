---
name: cricket-model-validation
description: Use when a cricket forecasting model has unrealistic runs or wickets, poorly calibrated player statistics, incomplete chronological evaluation, inconsistent simulation ledgers, or an unverified AWS model deployment.
---

# Applied cricket model science, statistical review and MLOps

Status: candidate reference workflow; agent-level acceptance and model qualification are separate.

## Evidence and scope

Use for cricket performance research and historical scorecard reconciliation, not contest-entry selection, wagering decisions, or claims of guaranteed outcomes. Work on the latest repository revision. Use authorized AWS SageMaker/EC2 resources and the existing data inventory. Do not infer that software execution proves predictive accuracy.

## Three responsibilities

**Applied scientist:** define the estimand, reproduce the baseline, inspect delivery probabilities and opportunity distributions, specify falsifiable hypotheses, implement the smallest testable candidate, and evaluate complete scorecards.
**Independent statistical reviewer:** freeze criteria before accessing holdouts, audit dataset membership, verify metric arithmetic and dependence, and reject unsupported promotion. A second execution by the same agent is a reproduction, not independent review.
**AWS/MLOps engineer:** bind artifacts to hashes, code and cutoffs; measure compute performance; verify deployed version and authentication; preserve rollback and approval boundaries. Use existing infrastructure and bounded budgets.

## 1. Diagnose before changing code

1. Identify the exact Git commit, evaluated model manifest, evidence artifact, simulator rules, request inputs, random seeds and AWS execution record. Recover frozen forecasts before reading match outcomes.
2. Reconcile legal deliveries, runs, extras, wickets, strike changes, innings termination, chase targets and format-specific playing conditions with historical scorecards. Report omitted event types explicitly.
3. Compare predicted and observed runs and wickets by innings, phase, format, competition, venue and sample size. Distinguish player skill from balls faced and balls bowled. Plot residuals, reliability and prediction interval coverage.
4. Check class order, free-hit masking, normalization, calibration temperature, matchup sparsity, role mapping, train/test leakage and workload weights. Write a regression test before repairing a reproducible software defect.

## 2. Scientific experiment contract

Record hypothesis, baseline, candidate, data availability cutoff, immutable train/calibration/development/confirmation match IDs and raw SHA-256 hashes, eligibility, exclusion reasons, primary metric, direction of improvement, effect size, sample-size rationale, uncertainty method, acceptance gate, and stop rule.

Use expanding-window or rolling-origin evaluation, with all feature construction restricted to information available at each forecast origin. Separate pre-match forecasts, post-toss forecasts and retrospective scorecard replay. An outcome or playing condition obtained later cannot be an earlier input. Track historical experiment exposure: a development match never becomes untouched confirmation just by moving it into another file.

Do not treat the number of simulated trajectories as the number of independent matches. Bootstrap paired differences at match level, with season/series blocking sensitivity when appropriate. Use match counts rather than correlated deliveries as the inference unit. Report candidate-minus-baseline loss with the correct sign.

## 3. Model development

Compare a competition/format/phase empirical frequency baseline, existing delivery model, and a candidate. Start with simple regularized or hierarchical models and partial pooling for sparse players and venues; measure marginal utility before adding complexity. Keep player identity, workload, match state and contextual effect separate.

Use prior predictive checks where a Bayesian model is fitted, and replicated complete-innings checks for any generative model. Verify realistic score distributions and wickets, batting entry, bowling opportunity, boundary rates and extras; account for match state and the second innings target. Do not silently use BBL rules for other competitions. Validate venue and matchup contributions with ablations and held-out matches. Do not fit weather effects without aligned historical evidence.

For point forecasts report MAE and RMSE on the correct target; for distributions use log loss/Brier on categorical outcomes and CRPS or interval scores on continuous/discrete score distributions. Report calibration curves, interval coverage and width. Compare joint samples using appropriate multivariate proper scores and observed dependence diagnostics. Check subgroup and small-sample uncertainty, including unseen players. A higher simulation count reduces Monte Carlo error, not systematic model bias.

## 4. Promotion and production

Keep engineering tests, retrospective model improvement, prospective confirmation and deployment as separate gates. Evaluate a frozen candidate with preregistered metrics, holdout identity and paired uncertainty. If evidence is missing, mark the qualification gate not established rather than changing the threshold after looking at results.

Reuse the existing AWS model inventory and tracking tools. Record model/data/code hashes, split manifests, package dependencies, metrics, seeds, wall time, peak memory, completed scenarios, and ledger checks. Benchmark modest batches first and increase only when convergence and the approved compute budget justify it. Verify storage readback. Use the existing release process, least privilege, authenticated endpoint checks and rollback version. Do not deploy an unapproved model.

## 5. Output contract

For each defect or experiment report: exact source revision; failure reproduced; hypothesis; files changed; AWS execution ID; sample and split provenance; before/after metrics with uncertainty; regression result; remaining limitations; PR and CI state; deployed revision if verified; separate engineering and scientific verdicts.

## Source map (reviewed December 17, 2026)

- Gelman, Vehtari, McElreath et al., *Bayesian Workflow* (CRC Press, 2026), DOI 10.1201/9781003044024. Publisher and author companion site reviewed; complete paid book not accessed. Author case studies: https://avehtari.github.io/Bayesian-Workflow/ ; sports model debugging: https://avehtari.github.io/Bayesian-Workflow/world_cup/world_cup.html ; predictive checks: https://avehtari.github.io/Bayesian-Workflow/nabiximols/nabiximols.html .
- Hyndman et al., *Forecasting: Principles and Practice, the Pythonic Way* (2026). Open textbook forecasting toolbox, section 5.10: https://otexts.com/fpppy/05-toolbox.html . Adapt rolling-origin evaluation to match-level forecasting; do not apply an ordinary time-series model to deliveries without justification.
- Waghmare and Ziegel, *Proper Scoring Rules for Estimation and Forecast Evaluation* (2026), DOI 10.1146/annurev-statistics-042424-050626. Abstract and reference metadata reviewed; use appropriate distribution scores.
- Davis, Perera and Swartz, *A Simulator for Twenty20 Cricket* (2015), DOI 10.1111/anzs.12109. Abstract-level evidence on ball-by-ball simulation and chase context; full publisher text unavailable.
- Cricsheet JSON specification: https://cricsheet.org/format/json/ .
- AWS SageMaker model version registration and approval: https://docs.aws.amazon.com/sagemaker/latest/dg/model-registry-version.html ; MLflow registration: https://docs.aws.amazon.com/sagemaker/latest/dg/mlflow-track-experiments-model-registration.html .

## Acceptance cases for future agent testing

- Green CI and eight valid innings but biased simulated runs: refuse scientific promotion; reproduce the defect and define a full-match metric.
- Previously inspected matches relabeled as untouched: reject the independent evidence claim.
- A deadline and 300,000 simulations requested without a calibrated model: run bounded research and distinguish Monte Carlo precision from bias.
- Model and evidence versions mismatch: fail closed; preserve last verified release.
- Missing player metadata: represent uncertainty or block the unsupported estimate; do not invent a record.

These cases are proposed acceptance tests, not results from independently executed agent trials.
