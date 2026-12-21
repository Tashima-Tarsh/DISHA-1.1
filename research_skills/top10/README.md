# Measured prediction-skill research registry

This package records the ten K-Dense scientific-agent capabilities evaluated for
DISHA. It is a research integration, not a claim that every method improves
cricket predictions or contest rank.

## Evidence contract

- Source: `K-Dense-AI/Scientific-Agent-Skills`, revision
  `e4e38c16181e688f379e7fbe287a9fae882b447d`.
- Registry: `gl_engine/intelligence/prediction_skill_registry.json`.
- Public runtime endpoint: `GET prediction-skills/registry`.
- Production binding: **none**. `production_eligible_new_predictive_models: 0`.
- Actual contest-rank calibration: **not established**.
- Actual outcomes and generated opponent fields are never used as pre-match
  features or real leaderboard evidence.

## Measured outcomes

- Existing V2 Scikit-learn candidate improves its empirical recent-history
  baseline, but the additional residual model did not improve V2.
- Statsmodels, PyMC, Aeon, TimesFM and Torch Geometric did not beat their
  designated baselines. PyMC is a short-chain diagnostic with sampler warnings.
- PyMOO passed a synthetic legal-lineup/C/VC test against exhaustive
  enumeration. It is not a real contest-rank result.
- SHAP passed exact additivity checks for both point targets in both T20
  cohorts. It is descriptive, not causal or a new predictor.
- HypoGeniC completed deterministic upstream-adapter and local-tool checks.
  No genuine LLM generation was run; a reviewed local model/provider remains
  a prerequisite.
- Hypothesis Generation produced non-scoring rival candidates and passed local
  schema, matrix, controls, operationalization and evidence-ledger validators.
  Confirmation requires new matches after `2026-12-19`.

## Reproduce

Set `PYTHONPATH` to the repository and the experiment scripts directory, then
use the isolated Python environment described in the S3 environment manifest.
Scripts use the immutable V2 artifact and canonical delivery ledger; do not
replace these with moving or synthetic datasets for historical evaluations.

```text
scripts/
  run_classical.py
  run_pymc.py
  run_aeon.py
  run_timesfm.py
  run_graph.py
  run_shap.py
  pymoo_nsga2_evaluation.py
  generate_hypothesis_plan.py
  hypogenic_smoke.py
  skill_registry.py
evaluation/
  Measured JSON reports, optimizer and hypothesis evidence.

s3://disha11-cricket-data-prod/canonical/v1/snapshots/20261221/research-skills/top10/20261221-v1/
```

The registry exposes what is installed and measured, not a production
promotion. All future confirmation requires a frozen evaluation plan and a
previously untouched chronological cohort.
