# Deployment Readiness

**Live Production Status:** `HEALTHY (with governance & ops actions open)`  
**Local Audit Branch Status:** `READY FOR PR (do not merge or deploy without explicit approval)`

| Gate | Status | Evidence |
|---|---|---|
| Production Lambda `runtime-Handler:prod` | **READY** | `v174`, `Active`, `955` invocations / `0` errors (7d) |
| Production Lambda `simulation-worker:prod` | **READY** | `v49`, `2` invocations / `0` errors (7d) |
| Frontend CloudFront distribution | **READY (origin)** / **BLOCKED (DNS)** | `EFHA82P7NUQVG` serves `ceb1c21`; `disha1-1.thenitishkr.in` DNS returns SOA only |
| S3 data & archive parity | **READY** | `AGENT_MANIFEST.json` `v1.4.8` (`9,568 B`) identical in both buckets |
| S3 Public Access Block | **READY** | All 4 block flags `true` on all 3 cricket buckets |
| Calibration flag consistency | **READY** | Receipt, Lambda `/readiness`, and S3 manifest all `true / true / true / true` |
| Model artifact parity | **PARTIAL** | `v3`/`v4` = `21` contests; `hero11_full_opponent_rank.json` = `20` contests |
| Weekly scheduler IAM | **PENDING LIVE CHECK** | Inline policy fixed; verify next Saturday `22:00 UTC` run has `0` errors |
| GitHub `main` branch protection | **BLOCKED (P0)** | Public repo has no protection or rulesets |
| Local repairs F-001..F-005 | **READY FOR PR** | Local unit/syntax/gate tests pass; push + full CI needed before merge |
