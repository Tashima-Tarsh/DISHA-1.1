# Statistical analysis and explainability completion — 2026-12-17

## Implemented and verified

- Provider discovery is normalized to the existing frontend contract through
  `frontend/src/providerContract.ts`, with a compiled JavaScript regression for
  identity/date/competition mapping and invalid-team rejection.
- `gl_engine/intelligence/statistical_analysis.py` implements validated centered
  PCA/SVD, explained variance/reconstruction error, missingness, K-S drift and
  PSI with explicit undefined-bin behavior.
- `gl_engine/intelligence/explainability.py` provides bounded TreeSHAP for the
  existing LightGBM artifact, with model/sample SHA-256 and no accuracy/causality
  claim.
- Real artifact explanation: 16 rows × 43 features × 9 delivery-event classes.
  Feature schema was repaired using the existing checksum-bound adapter before
  explanation; the original artifact was not overwritten.
- Optional SHAP dependency is pinned compatibly in `pyproject.toml`/`uv.lock`.
  No Superset, dbt agent, DataBridge, Query-Mind, E2B or unrelated package was added.
- Prohibited Ollama examples were removed from `.env.example`.

## Verification

- Full regression suite completed without failures.
- Frontend build/lint passed.
- SHAP regression tests passed in an isolated AWS environment.
- PR #172 merged as `dbc679da19e70907a6deaa490fabfee63299047e`.
- All CI checks passed.
- AWS runtime/frontend builds succeeded; Lambda version 20 deployed.
- Public health and release metadata serve `dbc679da19e70907a6deaa490fabfee63299047e`.
- SHAP evidence: `s3://disha11-cricket-data-prod/gl_research/quality_audits/20261217/lightgbm-shap-evidence.json`.

## Limits

These utilities describe data distributions and model behavior. They do not
prove predictive accuracy, causal effects, fantasy qualification or scientific
promotion. Independent confirmation, full-match calibration and interactive
Cognito browser acceptance remain separate requirements.
