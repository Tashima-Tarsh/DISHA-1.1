# Test & Live Probe Evidence

## Local Executed Checks (Branch `audit/full-repo-intelligence-and-wiring-20261231`)
| Command / Check | Result | Exit Code |
|---|---|---:|
| AST syntax check (`fusion.py`, `data_hub.py`, `optimization.py`, `edge/db.py`, `test_audit_wiring_repairs_20261231.py`) | **5/5 `SYNTAX OK`** | 0 |
| `tests/test_audit_wiring_repairs_20261231.py` (via LibreOffice Python 3.13 + minimal pytest shim) | **4/4 `PASS`** + `edge.db.upsert` happy-path assert `PASS` | 0 |
| `tests/test_spot_size_rank_selector.py` + `intelligence_tests/test_cvc_portfolio_guard.py` | **15/15 `PASS`** | 0 |
| `node scripts/test_aws_agent_gates.mjs` | **12/12 `PASS`** | 0 |

## Upstream CI / CD Evidence (`main` `ceb1c21`)
- PR `#327` CI (`52963572299`): **10/10 `SUCCESS`**
- `main` `#327` Deploy (`52964515411`): **11/11 `SUCCESS`**
- PR `#328` CI (`52967072615`): **10/10 `SUCCESS`** (`python-tests 3.11/3.12`, `runtime-package`, `frontend-typescript`, `frontend-lint`, `auth-tests`, `lineup-tests`, `backend-integration`, `no-fabrication-tests`, `build`)
- `main` `#328` Deploy (`52967969481`): **11/11 `SUCCESS`** (`deploy-runtime` `3m7s`)

## Live AWS Runtime Probes (`2026-12-31 ~20:58 IST`)
- `lambda invoke runtime-Handler:prod` `GET models` → `StatusCode: 200`, `ExecutedVersion: 174`, body HTTP `200`, `RESEARCH_MODELS`, 4 cohorts present
- `lambda invoke runtime-Handler:prod` `GET readiness` → `StatusCode: 200`, `ExecutedVersion: 174`, body HTTP `200`, `GRAND_LEAGUE_ENGINE_READY`, all 4 calibration flags `true`
- CloudFront `EFHA82P7NUQVG` (`--resolve` `d1oj5zy7nzcq8v.cloudfront.net`) `/release.json` → `{"source_revision":"ceb1c21f16e2bbd750dac2a864f76b9986f0fdb4","mode":"public-cloud-workspace-iam-admin","status":"PUBLISHED"}`
- CloudWatch 7d Lambda metrics: `runtime-Handler` `955/0`, `simulation-worker` `2/0`, `daily-refresh-Control` `14/0`, `drift-monitor` `1/0`, `fixture-poller` `None/None`, `weekly-training-Scheduler` `5/4` (last error `2026-12-24T20:39:56Z`; IAM policy verified fixed)
- S3 Public Access Block on all 3 cricket buckets → all 4 flags `true`

## Not Run Locally (External Tooling Unavailable)
- Full `pytest` suite (requires `numpy`/`pandas`/`duckdb`/`fastapi`/`ortools` — runs in GitHub Actions Python 3.11 & 3.12 once branch is pushed).
- `semgrep`, `schemathesis`, `pact-js`, `knip`, `dependency-cruiser`, `playwright` browser E2E against staging.
