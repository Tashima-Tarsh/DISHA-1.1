# Regularized Delivery Model Breakthrough (2027-01-01)

Following the head-to-head finding in [MODEL_HEAD_TO_HEAD_20270101.md](MODEL_HEAD_TO_HEAD_20270101.md) that `LogisticRegression(C=1.0)` improved `both_known` players but **overfit sparse newly-known players (`+0.0075` to `+0.0214` LL)**, we executed a strictly leak-free L2 regularization sweep (`C in {0.01, 0.02, 0.05}`) with a 6-month calibration window (`train_end=2026-04-22`, `calibration_end=2026-10-22`).

`C` was selected strictly by **minimum calibration log loss** (zero test-set peeking) and evaluated head-to-head against live incumbents (`models/v2/2026-12-26/`) on the identical holdout (`min(match_date) >= 2026-10-22`), with paired match-clustered bootstrap (`1,000` resamples) and Holm-Bonferroni (`m=4`).

- **Receipt (both S3 buckets):** `sha256: 2e7e19729d432c9fc0abc6c317f864b31281add29e412cc105e96b9c7322098d`
  - `s3://disha11-cricket-data-prod/reports/model-comparison/2027-01-01/reg_fast.json`
  - `s3://disha-cricket-evidence-foundation-archive-wcey2ak5ftu1/evidence/model-comparison/2027-01-01/reg_fast.json`
- **Source Cricsheet archive SHA-256:** `ac596097d310f382855f90bd47c21fc5fa436d00cab71f4cf0bb7ff4bf8130b8`

## 4/4 Winning Results (`C = 0.05` selected on every cohort)

| Cohort | Holdout (m / balls) | INC LL (`C=1.0`) | Prior CAND (`C=1.0`) | **NEW `C=0.05` LL** | **`delta LL`** | 95% CI | Holm `p` | **Brier Gain** | ECE (`INC -> NEW`) | `T` | Staged `v3` Artifact SHA-256 |
|---|---:|---:|---:|---:|---:|---|---:|---:|---|---:|---|
| **`male_T20`** | 262 / 58,935 | 1.596842 | 1.598100 | **1.575488** | **`-0.021354`** | `[-0.023770, -0.019340]` | **0.004** | **`-0.006057`** | `0.024538 -> 0.013352` (-46%) | 1.0335 | `64582de7be1f6e17590d42decc69ad6f1a26c5326f851874a8c3cb65d6c82f97` |
| **`female_T20`** | 100 / 22,584 | 1.541330 | 1.540093 | **1.514998** | **`-0.026332`** | `[-0.029839, -0.022941]` | **0.004** | **`-0.009538`** | `0.033674 -> 0.019204` (-43%) | 1.0506 | `d6058e0c4edd249da1251738b6db8516b72bd9d10e75e09f1cc532c251b50bc9` |
| **`male_ODI`** | 56 / 29,372 | 1.306795 | 1.306579 | **1.291286** | **`-0.015509`** | `[-0.019693, -0.011590]` | **0.004** | **`-0.005265`** | `0.012079 -> 0.007093` (-41%) | 1.0130 | `9a848f73a09ad67f4a2f2b450461795f12654e26bcbb2584253641ba3a88d5d2` |
| **`female_ODI`** | 11 / 5,467 | 1.291621 | 1.278929 | **1.270264** | **`-0.021357`** | `[-0.027253, -0.015532]` | **0.004** | **`-0.007033`** | `0.026074 -> 0.023560` (-10%) | 1.0000 | `736ef05ae056de01b9da7f75eaae3269e3acf1fe3b74915476c8b82fc13a8977` |

- All **4/4** cohorts beat live incumbents on **1,000/1,000 bootstrap resamples** (`p_holm = 0.004`).
- Temperature scaling collapsed from `T=1.10–1.18` (overfit) to **`T=1.00–1.05`** (well-calibrated out of the box!).
- Artifacts staged at `s3://disha-cricket-evidence-foundation-archive-wcey2ak5ftu1/models/v3/2027-01-01/{all-t20-male,all-t20-female,all-odi-male,all-odi-female}/model.json`; `models/v2/2026-12-26/` retained untouched as immutable rollback.
- **Note:** `prospective_rank_certified` remains `false` — improved delivery probabilities do NOT automatically certify pre-lock contest rank probabilities.
