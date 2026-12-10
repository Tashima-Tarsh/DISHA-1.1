# DISHA 1.1 — Upstream Source Manifest

## License & Integration Status

| Repository | URL | License | Integration | Reason |
|------------|-----|---------|-------------|--------|
| XIthSense | https://github.com/vincenzo-afk/xithsense | MIT | PERMITTED | Optimizer, ingestion parser, prediction engine, fantasy points |
| Doosra | https://github.com/sarthak213/Doosra | Proprietary (no license granted) | LICENSE_RESTRICTED | Cannot copy/modify code; architecture reference only |
| Cricsheet | https://cricsheet.org/ | ODC-By 1.0 | PERMITTED | Historical ball-by-ball data ingestion |
| Cricket Intelligence Lab | https://github.com/HalcyonVector/Cricket-Intelligence-Lab | — | PENDING | Not yet inspected |
| PitchNama | https://github.com/himmatsgrewal/pitchnama | — | PENDING | Not yet inspected |

## XIthSense (MIT — Integrated)

**Local source:** `D:\Downloads\xithsense-main.zip` (extracted to `D:\Temp\xithsense-extract\xithsense-main`)

Integrated components:
- `optimizer/lp_optimizer.py` — PuLP ILP solver + local search fallback for Dream11 XI selection
- `optimizer/captain_engine.py` — Captain/VC selection (best/safe/risk)
- `optimizer/scoring.py` — Mode-specific scoring, differential bonus, ownership estimation heuristic
- `optimizer/constraints.py` — Dream11 role/team/credit constraints
- `ingestion/parser.py` — Cricsheet JSON match parser (match types, bowler types, phases)
- `ingestion/fantasy_points.py` — Dream11 fantasy points calculator
- `ingestion/loader.py` — Cricsheet data loader (zip extraction, idempotent upsert, people metadata)
- `backend/services/engine.py` — Ensemble scoring (ML 40% + human rules 30% + form 20% + live 10%)
- `backend/services/prediction_service.py` — Prediction orchestration pipeline

## Doosra (Proprietary — NOT Integrated)

**Local source:** `D:\Downloads\Doosra-main.zip` (extracted to `D:\Temp\doosra-extract\Doosra-main`)

License prohibits copying, modification, derivative works, deployment, or use to build competing products. Architecture patterns (ingest → analytics → MCP server → agent copilot) were reviewed conceptually only. No Doosra code was copied into DISHA.

## Cricsheet (ODC-By 1.0 — Data Ingestion Permitted)

**Source:** https://cricsheet.org/downloads/all_json.zip

Historical ball-by-ball cricket data ingestion with attribution. Data remains subject to Cricsheet's ODC-By 1.0 license terms.

## Local Files Used

- `D:\Downloads\xithsense-main.zip` — XIthSense source (MIT)
- `D:\Downloads\Doosra-main.zip` — Doosra source (proprietary, reference only)

## Commit SHAs

Not available from local zip extraction. Git history not present in zips.
