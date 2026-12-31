# Feature Inventory

| Feature | Frontend | Backend / Entrypoint | Auth | DB / External | Status | Evidence |
|---|---|---|---|---|---|---|
| Service readiness & calibration flags | `SaaSApp.tsx:29` | `GET readiness` (`research_runtime_handler.py:143`) | Public / optional owner | S3 `contest-calibration-receipt.json` | **FULLY VERIFIED** | Live Lambda `v174` HTTP 200; 4 flags `true` match S3 receipt & `AGENT_MANIFEST v1.4.8` |
| Delivery research models catalog | — | `GET models` (`research_runtime_handler.py`) | Public | S3 `models/v2/2026-12-26/` | **FULLY VERIFIED** | Live Lambda `v174` HTTP 200; 4 cohorts (`male/female × T20/ODI`) |
| Ball-by-ball simulation & matchday | `Analysis.tsx` / `matchday.ts:6` | `POST analyze` / `POST matchday` (`research_runtime_handler.py:789`) | Public research / Auth for specialist ensemble | S3 models, optional EC2 specialist worker | **FULLY VERIFIED** | 955 invocations / 0 errors (7d); `STR vs STA` 300-sim post-match audited (`MAE 36.6`) |
| Fixture catalog & refresh | `Fixtures.tsx:31` | `GET model/fixtures` / `fixture-poller` | Public | S3 fixture feed | **PARTIALLY IMPLEMENTED** | `fixture-poller` Lambda had `None` invocations over 7d |
| Evidence query | `Evidence.tsx:22` | `POST model/evidence/query` | Public | S3 FAISS evidence index | **IMPLEMENTED BUT UNVERIFIED** | CI verifies FAISS 1.13.2→1.9.0 compat; not smoke-probed live this audit |
| Lineup generation & C/VC spot-tier guard | `Lineups.tsx:108` | `cvc_portfolio_guard.py` / `api_v1.py` | Public compute / Auth save | `duplication_model_v3.json`, `rank1_ev_calibrator_v4.json` | **FULLY VERIFIED** | PR `#327` live (`v174`): `130/140 (92.9%)` `MEGA_100K` selector survival; 15/15 unit tests |
| MCP Server (13 tools) | — | `gl_engine/aws_research_mcp.py` | AWS SigV4 for 7 warehouse tools; local stdlib for 6 guard tools | IAM API GW v1 / local artifacts | **FULLY VERIFIED** | `test_aws_research_mcp.py` in CI (`10/10` PR `#327`/`#328`) |
| Full opponent rank calibration CDF | — | `opponent_rank_calibration.py` | Internal | `hero11_full_opponent_rank.json` | **PARTIALLY IMPLEMENTED** | Still on `20` contests (`4,857,202` rows) vs `v3`/`v4` `21` contests (`4,918,198`) |
| Agent CLI & 5-Gate Validator | — | `scripts/aws_agent_run.mjs` | Local AWS CLI session | Lambda + S3 | **FULLY VERIFIED** | `12/12` gate tests passing incl. `>80%` exposure warning |
| Fusion status & toss trigger routes | Local portal only | `gl_engine/routes/fusion.py` | `require_admin` on mutating routes | Local Parquet / state machine | **FULLY VERIFIED** (repaired locally) | F-001/F-002 fixed: removed `"India"` default, surfaced Parquet `read_errors` |
| Data hub DuckDB status | Local portal only | `gl_engine/providers/data_hub.py` | Public read | Local DuckDB | **FULLY VERIFIED** (repaired locally) | F-003 fixed: surfaces `status="ERROR"` + `error_type` |
| Optimization format overs resolver | Local portal only | `gl_engine/routes/optimization.py:76` | Public compute (`POST /teams/save` requires auth) | Match catalog | **FULLY VERIFIED** (repaired locally) | F-004 fixed: catches `UnknownMatchError` specifically, logs unexpected errors |
| DuckDB batch upsert helper | — | `dream11-edge/edge/db.py:48` | Library | Local DuckDB | **FULLY VERIFIED** (repaired locally) | F-005 fixed: strict identifier regex + quoting + `try/finally` unregister |
| Weekly candidate training scheduler | — | `disha-cricket-weekly-training-Scheduler` | IAM role `CandidateRefresh` | CodeBuild + S3 | **IMPLEMENTED BUT UNVERIFIED** | Old 4 errors dated `2026-12-24`; IAM now allows `BatchGetBuilds` — verify next Sat |
| Legacy model training Lambda (`GENDER=male`) | — | `disha-cricket-model-training` | IAM | Legacy `models/v1/` | **BROKEN** | Hardcoded `GENDER="male"` (Issue `#320`); unused by `v2` cohorts |
| Retired commercial providers | — | `roanuz_*_api.py`, `sportmonks_api.py` | None | None (no-op stubs) | **OBSOLETE** | Return `UNAVAILABLE` / `[]`; zero live credentials or network calls |
| Custom domain `disha1-1.thenitishkr.in` | Browser | CloudFront `EFHA82P7NUQVG` | Public HTTPS | Public DNS | **BLOCKED** | Public DNS returns SOA only; CloudFront origin itself serves `ceb1c21` |
| Unused legacy UI files (5 files, 381 lines) | `CloudWorkspace.tsx`, etc. | Unimported | — | — | **OBSOLETE** | Not mounted by `SaaSApp.tsx`; left untouched pending local Vite build |
| Dead `legacy_bbl/` + `research_skills/` + 3 orphans | — | Deleted in PR `#328` | — | — | **OBSOLETE** (removed) | `-23,052` lines merged to `main` (`ceb1c21`), CI `11/11` green |
