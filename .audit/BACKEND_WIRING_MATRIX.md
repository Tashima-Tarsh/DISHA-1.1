# Backend Wiring Matrix

## Active Cloud Production Path (Verified)
```text
SaaSApp.tsx:29  ──► GET  model/readiness?specialists=1 ──► API GW / CloudFront proxy ──► Lambda runtime-Handler:prod (v174)
                                                                                          ├── _calibration_receipt(S3, BUCKET)
                                                                                          ├── hero11_contest_models_summary() [21 contests]
                                                                                          ├── opponent_rank_summary() [20 contests!]
                                                                                          └── prediction_skill_summary() [10 skills]

SaaSApp.tsx:30  ──► GET  model/fixtures                ──► Lambda runtime-Handler:prod ──► fixture_feed / fixture_snapshots (S3)
Fixtures.tsx:31 ──► GET  model/fixtures?provider=...   ──► Lambda runtime-Handler:prod ──► fixture_feed
matchday.ts:6   ──► POST model/matchday                ──► Lambda runtime-Handler:prod ──► analyze_fixture() + models/v2/2026-12-26/{cohort}
                                                                                          └── optional EC2 specialist worker (auth required)
Lineups.tsx:108 ──► POST model/lineup                  ──► Lambda runtime-Handler:prod ──► lineup_research.optimize()
Evidence.tsx:22 ──► POST model/evidence/query          ──► Lambda runtime-Handler:prod ──► FAISS evidence index (S3)
```

## Local FastAPI Path (`gl_engine/web_app.py`)
- **Total decorated routes found:** `139` across `gl_engine/api_v1.py`, `gl_engine/intelligence/api.py`, `gl_engine/match_workflow.py`, `gl_engine/teams.py`, and `gl_engine/routes/*.py`.
- **Auth enforcement matrix on mutating routes:**
  - `gl_engine/match_workflow.py` (`7/7` mutating): **AUTH** (`require_admin` / user dep)
  - `gl_engine/teams.py` (`3/3` mutating): **AUTH**
  - `gl_engine/routes/fusion.py` (`4/4` mutating): **AUTH** (`require_admin`) — F-001 fixed
  - `gl_engine/routes/matches.py` (`3/3` mutating): **AUTH** (`require_admin`)
  - `gl_engine/routes/optimization.py`: `/teams/save` (**AUTH**); `/generate`, `/simulate` (stateless compute, no auth — intentional for local research)
  - `gl_engine/routes/portal.py`: `/api/portal/solve-lineup` (stateless compute, no auth)
  - `gl_engine/api_v1.py`: `8/11` mutating **AUTH**; `/score`, `/score/evidence`, `/optimize` are stateless compute (no DB mutation)
- **Dev route rewrite (`frontend/src/saas/api.ts:6-9`):** maps `model/readiness` → `/api/v1/readiness` and `model/fixtures` → `/api/matches` when `import.meta.env.DEV` is true; prod uses `${VITE_API_BASE || "/api"}/${path}`.
- **Timeout & error handling:** `api.ts:28` enforces `AbortSignal.timeout(35000)` and `credentials: "omit"`, `cache: "no-store"`.

## Identified Wiring Gaps
1. `GET readiness` mixes `21`-contest `v3`/`v4` with `20`-contest `full_opponent_rank_calibration`.
2. Duplicate API Gateways (`4n8k6xdumc`, `majc14mc1m`) both named `disha-cricket-research-backend` (uncleaned infra sprawl).
3. `disha-cricket-fixture-poller` had `0`/no CloudWatch invocations over 7d; `disha-cricket-simulation-worker` had `2`.
4. `disha1-1.thenitishkr.in` DNS not yet pointed to `d1oj5zy7nzcq8v.cloudfront.net`.
