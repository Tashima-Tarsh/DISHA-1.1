# Repository Map

Measured on branch `audit/full-repo-intelligence-and-wiring-20261231` (after PR `#328` deleted `legacy_bbl/`, `research_skills/`, and 3 orphan `gl_engine/` modules — `-23,052` lines).

| Directory | File Count | Dominant Types | Role |
|---|---:|---|---|
| `data/` | 2,298 | `.json` (2,284), `.csv` (8), `.duckdb` (2), `.zip` (2) | Local historical Cricsheet & match fixtures |
| `gl_engine/` | 319 | `.py` (298), `.json` (19), `.csv` (2) | Core simulation, optimization, API, calibration, MCP |
| `intelligence_tests/` | 206 | `.py` (200), `.json` (5), `.md` (1) | Intelligence & guard unit tests |
| `frontend/` | 164 | `.ts` (62), `.tsx` (29), `.md` (42), `.mjs` (10) | Active React SaaS UI (`frontend/src/saas/`) |
| `tests/` | 112 | `.py` (108), `.json` (4) | Backend, API, safety, selector & regression tests |
| `scripts/` | 93 | `.py` (90), `.mjs` (2), `.bat` (1) | Operator CLIs, AWS agent runner, refit/audit scripts |
| `upstream/` | 75 | `.R` (14), `.rds` (10), `.Rd` (9), `.png` (11) | Reference R research artifacts (non-runtime) |
| `docs/` | 56 | `.md` (46), `.json` (9), `.tsv` (1) | Runbooks, MCP docs, calibration notes |
| `dream11-edge/` | 55 | `.py` (38), `.yaml` (3), `.txt` (5) | Companion package tested in CI (`edge/db.py` patched in F-005) |
| `infra/` | 43 | `.json` (25), `.py` (8), `.sql` (5), `.yml` (2) | AWS Lambda handler, packaging scripts, IAM/CFN templates |
| `edgeforge/` | 21 | `.py` (19), `.toml` (1) | Compatibility package referenced by `gl_engine/api_v1.py` |
| `internal/` | 10 | `.py` (5), `.json` (4) | Internal utilities |
| `.agents/` | 9 | `.md` (5), `.py` (3) | Repo-local skills (`ponytail`, `scientific-problem-selection`) |
| `n8n/` | 7 | `.json` (7) | Workflow automation exports |
| `spec/` | 3 | `.md` (3) | Specifications |

## Key Entry Points
- **AWS Runtime Lambda:** `infra/aws/research_runtime_handler.py`
- **Local FastAPI App:** `gl_engine/web_app.py`
- **Frontend SPA:** `frontend/src/App.tsx` → `frontend/src/saas/SaaSApp.tsx`
- **MCP Server:** `gl_engine/aws_research_mcp.py` (`python -m gl_engine.aws_research_mcp`)
- **Agent CLI Runner:** `scripts/aws_agent_run.mjs`
- **Runtime Packager:** `infra/aws/build_runtime.sh`

## Active Packaged Model Artifacts (`gl_engine/data/`)
- `calibrated_phase_priors.json` (`28,737 B`, 17 cohorts, 5 refs)
- `duplication_model_v3.json` (`15,031 B`, 21 contests / `4,918,198` teams, AUC `0.9111`, 4 refs)
- `rank1_ev_calibrator_v4.json` (`6,748 B`, 21 contests, Top-100 AUC `0.7370`, Top-10 AUC `0.7679`, 4 refs)
- `hero11_field_duplication.json` (`5,298 B`, 20 contests, 2 refs)
- `hero11_full_opponent_rank.json` (`472,977 B`, 20 contests / `4,857,202` rows, 4 refs — lagging `v3`/`v4` by 1 contest)
- `xgboost_fantasy_model.json` (`239,303 B`, 1 ref) + `xgboost_fantasy_model.provenance.json` (`792 B`, metadata)
