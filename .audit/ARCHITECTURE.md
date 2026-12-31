# DISHA-1.1 Architecture

**Audited Revision:** `ceb1c21` (`main`) → working branch `audit/full-repo-intelligence-and-wiring-20261231`  
**Audit Date:** `2026-12-31`  
**AWS Account / Region:** `602322433189` / `ap-southeast-2`

## Purpose
Cricket Grand League research, delivery-level ball-by-ball simulation, ownership/duplication modeling, and portfolio selection engine calibrated against Cricsheet historical archives and real Hero11 ranked contest PDFs.

## High-Level Topology
```text
Browser (frontend/src/saas/SaaSApp.tsx)
  └── CloudFront EFHA82P7NUQVG (d1oj5zy7nzcq8v.cloudfront.net)
        └── S3 disha-cricket-production-edge-frontend-p53sapdai4ob

API & Compute Layer (AWS ap-southeast-2)
  ├── API GW REST v1: 74iot0ejmj (model-research), 4n8k6xdumc + majc14mc1m (duplicate research-backend)
  ├── Lambda runtime-Handler:prod (v174, python3.11, 2048 MB, 79.2 MB zip)
  │     ├── infra/aws/research_runtime_handler.py (952 lines)
  │     ├── gl_engine/intelligence/* + packaged gl_engine/data/ (v3/v4/17 phase cohorts)
  │     └── 955 invocations / 0 errors (7d)
  ├── Lambda simulation-worker:prod (v49, python3.11, 3008 MB) — 2 invocations / 0 errors (7d)
  ├── Local / Self-Hosted FastAPI: gl_engine/web_app.py (139 decorated routes across routers)
  ├── Scheduled Lambdas: daily-refresh-Control (14/0), drift-monitor (1/0), weekly-training-Scheduler (IAM repaired 2026-12-30), fixture-poller (idle 7d)
  └── EC2 i-010459039afd62e45 (t3.xlarge, running since 2026-12-11, 0.75% avg CPU idle days)

Data & Storage Layer
  ├── S3 disha11-cricket-data-prod (AGENT_MANIFEST v1.4.8, calibration receipts, PDFs, prelock/postmatch)
  ├── S3 disha-cricket-evidence-foundation-archive-wcey2ak5ftu1 (models/v2/2026-12-26/{male,female}_{T20,ODI}, manifest mirror)
  ├── DynamoDB: cricket-match-states, cricket-saved-teams (disha66-gov-otp belongs to another app)
  └── Local DuckDB: data/*.duckdb (Cricsheet archive, dream11-edge)

Agent & MCP Integration
  ├── scripts/aws_agent_run.mjs (one-command CLI + 12/12 gate tests)
  └── gl_engine/aws_research_mcp.py (13 stdio MCP tools)
```

## Technology Stack
- **Backend:** Python 3.11/3.12, FastAPI, Pydantic v2, NumPy, SciPy, scikit-learn, DuckDB, OR-Tools, FAISS, boto3
- **Frontend:** React + TypeScript, Vite, Tailwind CSS v4 (`@tailwindcss/vite`), `motion/react`, `tesseract.js`
- **CI/CD:** GitHub Actions (`.github/workflows/ci.yml`, `bbl-snapshot.yml`) using IAM OIDC roles (`disha11-github-main-runtime-release`, `disha11-github-main-frontend-release`)

## Reference Tooling Policy
Evaluated methodology from `BMAD-METHOD`, `superpowers`, `GitNexus`, `Serena`, `gsd-core`, `Knip`, `Dependency Cruiser`, `Semgrep`, `Schemathesis`, `Pact`, `Playwright`. Zero redundant dependencies added; static AST/regex/live-AWS probes executed without mutating production or installing third-party repos.
