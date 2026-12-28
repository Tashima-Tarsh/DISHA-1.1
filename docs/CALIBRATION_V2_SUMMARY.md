# Hero11 Empirical Calibration Summary (v2)

**Manifest:** `s3://disha11-cricket-data-prod/gl_research/AGENT_MANIFEST.json` (`v1.3.0`)
**Archive:** `s3://disha11-cricket-data-prod/gl_research/actual_contest_calibration/`
**Parsed Universe:** **`3,897,502 / 3,897,502` (`100.0%`)** real entries across **16 unique matches (18 PDFs)**, including both `rank_2.pdf` overflow files for 500k+ mega contests.

## Pipeline Scripts
- [`scripts/parse_hero11_pdfs_v2.py`](../scripts/parse_hero11_pdfs_v2.py): Exact PDF vector cell-rectangle extraction (0.01pt header bounds from `page.get_drawings()`). Fixes prior line-wrap bugs on `REN_vs_HUR`, `SCO_vs_HUR`, and mid-word player wraps (`Chamindu Wickramasinghe`, `Team#` splits).
- [`scripts/build_rank1_calibrator_v2.py`](../scripts/build_rank1_calibrator_v2.py): Fits `duplication_model_v2.json` and `rank1_ev_calibrator_v2.json` with strict **16-fold Leave-One-Match-Out (LOMO)** cross-validation.

## Key Out-of-Sample Results (16-Fold LOMO)

### 1. Duplication Model (`duplication_model_v2.json`)
| Metric | v1 (`log10_spots` only) | v2 (Multivariable + Team Classifier) |
|---|---:|---:|
| Contest-level `R²` (in-sample) | `0.0028` | **`0.5272`** |
| Contest-level `R²` (LOMO) | `-0.1876` | **`0.2284`** |
| Contest-level RMSE (LOMO) | `0.0619` | **`0.0499`** |
| Team-level clone classifier ROC-AUC (LOMO, 32k teams) | — | **`0.8881`** |
| Team-level clone classifier Brier (LOMO vs `0.2499` baseline) | — | **`0.1598`** (-36%) |

### 2. Multi-Tier Ownership Calibrator (`rank1_ev_calibrator_v2.json`)
- Training universe: **160** Top-10 teams, **1,600** Top-100 teams, **32,000** sampled real field teams.
- **Top-10 vs Field LOMO ROC-AUC:** **`0.6651`** (median `0.6362`)
- **Top-100 vs Field LOMO ROC-AUC:** **`0.6421`** (median `0.6415`)
- **Top-100 Top-Decile Lift:** **`1.57×`**
- **Rank #1 Hard-Gate Pass:** **`16 / 16` (`100.0%`)**
- **Top-100 Brier vs Baseline:** `0.04574` vs `0.04535` (ownership alone ranks/filters well but cannot produce calibrated win probabilities without player-point projections).

### 3. Rank-Band Ownership & Duplication Curve (`3,897,502` Teams)

| Rank Band | Clone Rate (Mean) | Median `C%` | Median `VC%` | Median `Avg Sel%` | Avg `<20%` Picks | Avg `<10%` Punts |
|---|---:|---:|---:|---:|---:|---:|
| **Top 10 (`160`)** | **`16.9%`** (`83.1%` solo) | **`5.95%`** | **`5.04%`** | **`56.26%`** | **`1.27`** | **`0.31`** |
| **Top 100 (`1,600`)** | **`25.3%`** | **`6.68%`** | **`5.25%`** | **`57.84%`** | **`1.19`** | **`0.28`** |
| **Top 1%** | **`35.0%`** | **`9.24%`** | **`5.64%`** | **`60.12%`** | **`1.03`** | **`0.22`** |
| **Top 10%** | **`50.2%`** | **`14.36%`** | **`7.68%`** | **`64.09%`** | **`0.84`** | **`0.17`** |
| **Middle 50%** | **`54.2%`** | **`15.45%`** | **`9.33%`** | **`64.05%`** | **`0.67`** | **`0.19`** |
| **Bottom 25%** | **`30.0%`** | **`7.70%`** | **`6.91%`** | **`59.94%`** | **`1.27`** | **`0.51`** |
| **All Field (`3.90M`)** | **`48.4%`** | **`13.34%`** | **`8.78%`** | **`62.80%`** | **`0.85`** | **`0.26`** |

## Honest Baseline ROI & `full_fantasy_calibrated` Gate
- **Historical baseline (`historical_roi_16_matches.json`, 16 matches / 27 entries):** `₹1,161.00` spent → `₹609.77` won (**`-₹551.23`, `-47.48%` ROI**), `13/27 (48.1%)` cashed, `3` Top-5% finishes (best `#5,406 / 211,465 = Top 2.56%`), `0` Top-1% / Top-10 absolute finishes.
- **Diagnostic finding:** Historical user Mega entries passed ownership hard gates **`21/23 (91.3%)`** and scored **`90.1st percentile`** on the ownership-geometry model — meaning the performance gap is **player ceiling / C-VC accuracy and manual fades**, not chalky ownership.
- **Lambda calibration receipt (`calibration/v1/contest-calibration-receipt.json`):** `contract_version: "v1.1"`, **`qualifying_contests: 2 / 20`** (`ind-vs-sl-3rd-t20i-2026-12-27`, `thu-vs-ren-bbl14`), **`full_fantasy_calibrated: false`**. `research_runtime_handler.py` and `contest_rank.py` strictly require `20` immutable prospective pre-lock → post-match pairs (`field_observed_at < forecast_cutoff < result_observed_at`).
