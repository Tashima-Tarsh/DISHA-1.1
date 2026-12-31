# Database & Storage Audit

## DynamoDB (`ap-southeast-2`)
| Table | Owner App | Notes |
|---|---|---|
| `cricket-match-states` | `DISHA-1.1` | Active match state store |
| `cricket-saved-teams` | `DISHA-1.1` | Active saved lineup store |
| `disha66-gov-otp` | Separate app | Do NOT touch from `DISHA-1.1` |

## S3 Storage (`ap-southeast-2`)
| Bucket | Public Access Block | Contents |
|---|---|---|
| `disha11-cricket-data-prod` | All 4 flags `true` | `AGENT_MANIFEST.json` (`v1.4.8`, `9,568 B`), `calibration/v1/contest-calibration-receipt.json`, `gl_research/actual_contest_calibration/` (14 BBL PDFs + prelock/postmatch/autopsy JSONs) |
| `disha-cricket-evidence-foundation-archive-wcey2ak5ftu1` | All 4 flags `true` | `models/v2/2026-12-26/{all-t20-male,all-t20-female,all-odi-male,all-odi-female}`, mirrored `AGENT_MANIFEST.json` (`v1.4.8`, `9,568 B`) |
| `disha-cricket-production-edge-frontend-p53sapdai4ob` | All 4 flags `true` | Published Vite SPA (`release.json` = `ceb1c21`) |

## Local DuckDB & Parquet
- `data/*.duckdb` (`2` files): queried read-only in `gl_engine/providers/data_hub.py:31`. **F-003 fixed** so DuckDB open/query failures report `status="ERROR"` and `error_type` instead of silently reporting `"UNAVAILABLE"`.
- `dream11-edge/edge/db.py:53`: **F-005 fixed** — `upsert()` now validates `table` and all column names against `^[A-Za-z_][A-Za-z0-9_]*$`, double-quotes identifiers, and calls `con.unregister("_tmp")` in `finally`.
- `gl_engine/routes/fusion.py:38-44`: **F-002 fixed** — Parquet read errors now return `status="degraded"` with `read_errors`.

## Data Integrity Note
- `STR_vs_STA` (`2026-12-31`) full Rank/Team PDF is NOT yet in either S3 bucket (only `postmatch-2026-12-31-str-vs-sta.json` and autopsy JSON).
- `hero11_full_opponent_rank.json` (`20` contests / `4,857,202` rows) trails `duplication_model_v3.json` and `rank1_ev_calibrator_v4.json` (`21` contests / `4,918,198` rows) by 1 contest (`SCO_vs_THU`).
