# Implementation Register

Branch: `audit/full-repo-intelligence-and-wiring-20261231` (based on `main` `ceb1c21`).  
**Not merged to `main`, not deployed to production** (per explicit audit rule).

## Prior Merged Work (Live on AWS `v174` / `sim-worker v49`)
- **PR `#327` (`76eb5fb`):** Widened empirical `spot_size_profile()` & `audit_rank1_blueprint()` bands (`MEGA_100K` selector survival `22/140 = 15.7%` → `130/140 = 92.9%`), converted `dup_v3` clone veto to soft EV divisor `1/(1+clone_prob)`, added `max_player_exposure=0.80` cap (wired into MCP).
- **PR `#328` (`ceb1c21`):** Purged dead `legacy_bbl/` (10 files + 8 tests), `research_skills/` (60 files + 1 test), and 3 zero-import orphan `gl_engine/` modules (`-23,052` lines); synced `scripts/aws_agent_run.mjs` bands + exposure warning (`12/12` tests); replaced `test_optimizer.py` in CI with `test_spot_size_rank_selector.py`.
- **S3 `AGENT_MANIFEST.json` `v1.4.8`:** Synced identically to both cricket buckets (`9,568 B`).

## Repairs Implemented on Current Local Audit Branch
| Finding | File Modified | Change | Test |
|---|---|---|---|
| **F-001** | `gl_engine/routes/fusion.py:87` | Removed hardcoded `"India"` default; require explicit `toss_winner` & valid `toss_decision` (`bat`/`bowl`/`field`) → `422` | `tests/test_audit_wiring_repairs_20261231.py::test_f001_f002_*` |
| **F-002** | `gl_engine/routes/fusion.py:33-57` | Replaced silent `except Exception: pass` on Parquet reads with `read_errors` dict & `status="degraded"` | `tests/test_audit_wiring_repairs_20261231.py::test_f001_f002_*` |
| **F-003** | `gl_engine/providers/data_hub.py:37` | Replaced silent `except Exception: pass` on DuckDB open with `status="ERROR"` & `error_type` | `tests/test_audit_wiring_repairs_20261231.py::test_f003_*` |
| **F-004** | `gl_engine/routes/optimization.py:87` | Narrowed `except` to `UnknownMatchError`; log unexpected failures | `tests/test_audit_wiring_repairs_20261231.py::test_f004_*` |
| **F-005** | `dream11-edge/edge/db.py:48-65` | Added `_IDENT_RE` identifier validation, double-quoting, and `try/finally` unregister in `upsert()` | `tests/test_audit_wiring_repairs_20261231.py::test_f005_*` + happy-path assert |
