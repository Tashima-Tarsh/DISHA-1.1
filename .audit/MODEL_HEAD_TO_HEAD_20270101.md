# Model Candidate-vs-Incumbent Head-to-Head Evaluation (2027-01-01)

**Receipt (immutable, both S3 buckets):**
- `s3://disha11-cricket-data-prod/reports/model-comparison/2027-01-01/inc_vs_cand_head_to_head.json`
- `s3://disha-cricket-evidence-foundation-archive-wcey2ak5ftu1/evidence/model-comparison/2027-01-01/inc_vs_cand_head_to_head.json`
- **Receipt SHA-256:** `d01b546c95d071d01d05ed020f1c8c5cdf876adbfeb5c77096d1672211b864b6`
- **Source Cricsheet Archive SHA-256:** `ac596097d310f382855f90bd47c21fc5fa436d00cab71f4cf0bb7ff4bf8130b8`

## Protocol (Strictly Leak-Free)
- **Incumbent (`INC`):** `models/v2/2026-12-26/{all-t20-male,all-t20-female,all-odi-male,all-odi-female}` (`train_end=2025-01-01`, `calibration_end=2026-01-01`).
- **Candidate (`CAND`):** `models/refresh/v1/ac596097.../be15e03.../{male,female,male-ODI,female-ODI}` (`train_end=2026-08-23`, `calibration_end=2026-10-22`).
- **Common Holdout:** `min(match_date) >= 2026-10-22` (strictly after both `INC` and `CAND` train & calibration cutoffs; `0` created-date straddle matches excluded).
- **Inference Parity:** All 4 candidate log-loss values match original CodeBuild manifests to **6 decimal places**.
- **Statistics:** Paired match-clustered multinomial bootstrap (`1,000` resamples, seed `20270101`), Holm-Bonferroni correction across `m=4` cohorts.

## Results

| Cohort | Matches / Deliveries | INC LL | CAND LL | `delta (CAND-INC)` | 95% CI | Holm `p` | INC / CAND Brier | INC / CAND ECE | Decision |
|---|---:|---:|---:|---:|---|---:|---|---|---|
| `male_T20` | 262 / 58,935 | **1.596842** | 1.598100 | `+0.001258` | `[-0.001145, +0.003337]` | 0.768 | **0.735229** / 0.736282 | **0.024538** / 0.025583 | **REJECTED_CANDIDATE** |
| `female_T20` | 100 / 22,584 | 1.541330 | 1.540093 | `-0.001237` | `[-0.005861, +0.002778]` | 1.000 | 0.725155 / 0.724111 | 0.033674 / 0.030135 | **REJECTED_CANDIDATE** |
| `male_ODI` | 56 / 29,372 | 1.306795 | 1.306579 | `-0.000216` | `[-0.003246, +0.003367]` | 1.000 | **0.627082** / 0.628331 | **0.012079** / 0.012970 | **REJECTED_CANDIDATE** |
| `female_ODI` | 11 / 5,467 | 1.291621 | **1.278929** | **`-0.012692`** | `[-0.020972, -0.004920]` | **0.004** | 0.630641 / **0.626652** | 0.026074 / **0.013098** | **PROMOTE_ELIGIBLE** (`n=11` small-sample caveat) |

## Root-Cause Discovery (Why 3/4 Candidates Were Rejected)
Decomposing deliveries by player coverage reveals a systemic sparse-player overfitting issue in `LogisticRegression(C=1.0)` combined with a narrower candidate calibration window (`180` / `73` / `25` matches vs incumbent `1,080` / `541` / `101`):

| Cohort | `both_known` `delta_ll` | `cand_only_newly_known` `delta_ll` | `either_unseen` `delta_ll` |
|---|---:|---:|---:|
| `male_T20` | **-0.003435** (48.3%) | **+0.013295** (14.3%) | +0.002706 (37.4%) |
| `female_T20` | **-0.003917** (78.9%) | **+0.021387** (13.2%) | -0.012261 (7.9%) |
| `male_ODI` | **-0.006228** (33.4%) | **+0.007509** (22.5%) | +0.000399 (44.1%) |
| `female_ODI` | **-0.017610** (58.3%) | **-0.005574** (29.1%) | **-0.006395** (12.6%) |

- On `male_T20`, `CAND` **significantly worsened** multiclass Brier (`+0.001052`, 95% CI `[+0.000008, +0.001907]`, `p=0.035`).
- In all three rejected cohorts, `CAND` genuinely improved players known to both models (`-0.0034` to `-0.0062`), but **severely overfit newly-seen sparse players (`+0.0075` to `+0.0214`)**.
- **Recommended next training improvement:** Tune stronger L2 regularization (`regularization_c < 1.0`), apply minimum-delivery thresholds to player/matchup features, and widen the temperature-calibration window.

## `female_ODI` Promotion Status
- `female_ODI` strictly beats incumbent across **all 3 phases** (PP `-0.0100`, Middle `-0.0128`, Death `-0.0173`), **both innings** (Inn 1 `-0.0059`, Inn 2 `-0.0214`), **all 3 coverage buckets**, and **all 3 extreme classes** (`6` top-decile lift `2.00x -> 4.01x`, `4` lift `1.23x -> 1.49x`, `WICKET` lift `1.65x -> 1.86x`), with `1,000/1,000` bootstrap resamples favoring `CAND`.
- **Sample-size limitation:** Holdout contains only **`n=11` matches** (`2026-10-23 .. 2026-12-20`). Not yet silently swapped into Lambda `FEMALE_ODI_MODEL_PREFIX`; immutable rollback `models/v2/2026-12-26/all-odi-female/` preserved.
