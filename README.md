# DISHA-1.1 / STRIKE//OS — Cricket research intelligence

Existing React/FastAPI platform, local historical delivery modeling, chronological calibration and joint match simulation. There is no default live fixture, no synthetic fallback in the direct intelligence path, and no automatic paid contest entry.

## Current research service and evidence status (2026-12-17)

The public application is [disha1-1.thenitishkr.in](https://disha1-1.thenitishkr.in/). The AWS research runtime is distinct from the standalone FastAPI process. The dated [analysis and explainability ledger](docs/ANALYSIS_EXPLAINABILITY_20261217.md) records PR #172, Lambda version 20 and deployed revision `dbc679da19e70907a6deaa490fabfee63299047e`; these are recorded deployment observations, not a claim that every subsequent commit is deployed.

| Capability | Current evidence / boundary |
| --- | --- |
| AWS research runtime | Authenticated `POST /app/matchday`; recorded research response and persistence readback in the [engineering ledger](docs/ENGINEERING_COMPLETION_20261217.md). |
| Fixture and lineup workflow | Explicit connected fixture, validated player pool and XI; see [architecture](docs/ARCHITECTURE.md) and [optimizer](docs/GRAND_LEAGUE_OPTIMIZER.md). |
| Historical MCP | Use `python -m gl_engine.aws_research_mcp` with an authorized AWS credential chain and the `cricket-mcp` extra. The legacy stdio server is not the validated AWS entry point. See [AWS MCP guide](docs/AWS_CRICKET_MCP.md). |
| Statistical diagnostics | Centered PCA/SVD, missingness, KS/PSI drift and bounded TreeSHAP are implemented; the dated ledger records a real 16-row, 43-feature, 9-class explanation. They do not establish causal effects or forecast accuracy. |
| Model qualification | Research-only; independent BBL confirmation, full-match/fantasy calibration and scientific promotion are outstanding. |
| Browser acceptance | Interactive Cognito acceptance remains unverified in the dated engineering ledger. |

Read the [project audit](docs/PROJECT_AUDIT_20261217.md), [BBL qualification requirements](docs/BBL_SCIENTIFIC_QUALIFICATION_20261216.md), [full-match evaluation](docs/FULL_MATCH_EVALUATION_20261217.md) and [phase diagnostics](docs/PHASE_DIAGNOSTIC_EVALUATION_20261217.md) for evidence and limitations. The independent BBL gate calls for 80 genuinely untouched matches; the previous 42-match set is development-contaminated and cannot substitute for that gate. No certified fantasy outcome or rank guarantee is claimed.

### Legacy API maintenance

Keep explicitly retired HTTP 410 routes and compatibility modules until callers and regression tests establish that they can safely be removed. The legacy `GET /api/match/current` contract retains its field names, but missing venue and overs observations return JSON null rather than hardcoded defaults. Strict custom-fixture ingestion requires supplied teams, venue, toss and 22 validated player records; obsolete fallback generation is removed.

## Repository map

| Path | Purpose |
| --- | --- |
| `gl_engine/` | Primary FastAPI backend (`web_app.py`, `routes/`), DB path resolver (`db_paths.py`), capabilities, providers, and intelligence runtime |
| `frontend/` | React 19 + TypeScript + Vite application |
| `edgeforge/`, `dream11-edge/` | Separate compatibility engines; retained with explicit tests |
| `legacy_bbl/` | Legacy v1 BBL/WBBL prototype modules retained for regression test coverage |
| `tests/`, `intelligence_tests/` | Maintained test suites |
| `data/cricsheet/` | Historical training inputs; retain exact source records |
| `data/research/dc_vs_sw/` | DC vs SW research dataset and contest artifacts |
| `data/*.duckdb` | Historical DuckDB archives (`t20.duckdb`, `cricsheet_wt20.duckdb`) |
| `scripts/` | Offline training (`train_delivery_model.py`) and local launcher (`start_server.bat`) scripts |
| `infra/`, `n8n/`, `browser/` | AWS infrastructure, n8n workflows, and browser userscript |
| `docs/` | Engineering and operating documentation (see `docs/README.md`; dated audit history in `docs/history/`) |
| `archive/` | Historical reports, old specs, and retired manual scripts; not live inputs |

See [documentation index](docs/README.md), [repository audit and maintenance notes](docs/REPOSITORY_HYGIENE.md), and [archive inventory](archive/README.md). Legacy v1 modules live in `legacy_bbl/`, research datasets live under `data/research/`, and the isolated test fixture in `tests/fixtures/` is never a runtime data source.

## Run the application

Install the existing backend dependencies and build the frontend:

    pip install -e ".[dev,intelligence]"
    cd frontend && npm ci && npm run build && cd ..
    python run_server.py

For standalone development, the existing Docker Compose setup can run with `CRICKET_ADMIN_TOKEN` configured. This is not the deployed AWS research service. Use the authorized AWS environment for operational research; see the runtime status below.

## Train from a real archive already in the repository

    python -m gl_engine.intelligence train --source data/cricsheet/ipl_json.zip --gender male
    python -m gl_engine.intelligence train --source data/cricsheet/it20s_female --gender female

Training partitions are chronological by distinct match date. Explicit --train-end and --calibration-end may be supplied together. Models are saved to var/intelligence/male.json and female.json, or to --directory / CRICKET_INTELLIGENCE_DIR. Test log loss and multiclass Brier score are recorded alongside uncalibrated and training-frequency baselines. CI produces evaluated JSON artifacts. Never treat evaluated delivery probabilities as a calibrated full-match score or contest-rank probability.

## Analyze a confirmed fixture

    python -m gl_engine.intelligence analyze --fixture /path/to/confirmed-fixture.json --simulations 100

The fixture contract requires: match_id (letters, digits, hyphen, underscore), match_date (ISO date), gender (male/female), format (T20/IT20), source, xi_confirmed and batting_first_confirmed (true), team_a and team_b (eleven objects with Cricsheet id and name, ordered by expected batting position; A bats first), bowling_attack_a and bowling_attack_b (five to eleven unique IDs from the corresponding XI). All modeled players require training coverage; the match date must follow the artifact's final held-out date. Missing or incompatible evidence causes execution to fail.

Reports are persisted atomically in var/intelligence/reports/<match_id>.json. The AI Analyst workspace calls the existing FastAPI app directly. GET /api/intelligence/status reports the real model inventory; POST /api/intelligence/analyze requires the existing administrator bearer token and an explicit fixture; GET /api/intelligence/report/<match_id> returns the saved report.

The nine-event simulator omits compound deliveries, fielding, some dismissal types, weather and pitch effects. Only represented delivery events are trained; excluded counts are recorded. Full-match and fantasy-score calibration, remaining reference model integration, production load testing and independent certification are not established.

## Verify

    pip install -e ".[dev,intelligence]" -e "./dream11-edge[dev]"
    python -m pytest -q
    cd frontend && npm ci && npm run build && npm run lint

The root pytest configuration covers `tests/`, `intelligence_tests/` and `dream11-edge/tests/`. Optional TreeSHAP utilities require the `explainability` extra. See [.github/workflows/ci.yml](.github/workflows/ci.yml) for the actual CI matrix.

See docs/DEPLOYMENT.md for existing deployment configuration, docs/INTELLIGENCE_REFERENCE_RUNTIME.md for the model registry and docs/FREE_WBBL_N8N.md for existing free browser intake.


## Automatic historical evidence resolution

Build the identity and opportunity index once from installed archives. Multiple --source arguments merge historical records, deduplicate byte-identical match IDs and reject conflicting records. Supply the official Cricsheet people.csv with --registry if available.

    python -m gl_engine.intelligence index-evidence --source data/cricsheet/ipl_json.zip --gender male

The index is stored alongside trained models as male-evidence.json or female-evidence.json. When installed, the analysis path resolves names (optional explicit IDs), rejects ambiguous/missing identities, samples batting order from historical entry-position counts using M20, and uses M21 to schedule eligible bowlers according to observed full-innings legal-ball workloads. Bowling attack lists become optional if at least five XI members have positive historical bowling evidence. Estimates are recorded in the report; zero batting-entry samples use an explicitly smoothed position prior. This is not independent verification of the current XI, official batting order or future overs. Full names may remain ambiguous without a complete registry; trained model coverage is still mandatory. No external download or fake replacement data occurs.

## Open-data-only operating policy

No commercial cricket credentials or subscriptions are required. Cricsheet is the historical archive; public references are discovery-only. Authorized public observations can be recorded at `/api/v1/free/xi-observations`, `/api/v1/free/toss-observations` and `/api/v1/free/scorecard-observations`. Read recent scorecard evidence at `/api/v1/free/scorecards/{match_id}`. Two agreeing submitted source reports are explicitly unattested, not independent authentication. Retired commercial routes return HTTP 410. No unauthorized scraping or fabricated observations.
