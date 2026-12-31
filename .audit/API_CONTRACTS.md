# API Contracts

## Cloud Runtime Lambda (`infra/aws/research_runtime_handler.py`)
**Required Event Format:** API Gateway REST v1 (`httpMethod`, `pathParameters.proxy`, `headers`, `queryStringParameters`, `body`). HTTP API v2 `rawPath` events return `404`.

| Method | Proxy Path | Request Constraints | Live Probe / Status |
|---|---|---|---|
| `GET` | `readiness` | Optional `?specialists=1` | HTTP `200` (`v174`), `full_fantasy_calibrated=true` |
| `GET` | `models` | None | HTTP `200` (`v174`), 4 active `2026-12-26` cohorts |
| `POST` | `analyze` | `research_only: true`, `fixture`, `simulations` (`2–50`), `seed` (`uint32`), body `<= 100 KB`, finite JSON only | Verified in production (`STR vs STA` 300 sims) |
| `POST` | `matchday` | Same + `competition`, sourced player `role`s, optional calibration/specialist flags (`ensemble` requires auth) | Verified via `SaaSApp` contract |
| `POST` | `actual-result` / `score` / `lineup` | Strict key-set checks, SHA-256 bindings on stored forecast/team records | Verified in CI (`backend-integration`, `auth-tests`) |

## MCP Server (`gl_engine/aws_research_mcp.py`, stdio)
- **7 IAM-authenticated AWS evidence tools:** `cricket_player_career`, `cricket_phase_stats`, `cricket_head_to_head`, `cricket_dismissals`, `cricket_situational`, `cricket_team_form`, `cricket_gl_run_readiness` (strict ISO cutoff date, canonical ID regex, response size bounded to `2 MB`, no redirects).
- **6 pure-stdlib GL/guard tools:** `cricket_calibration_status`, `cricket_spot_size_profile`, `cricket_audit_captain_overs`, `cricket_audit_rank1_blueprint`, `cricket_audit_problem_constraints`, `cricket_select_spot_portfolio` (includes `max_player_exposure: float = 0.80` from PR `#327`).

## Local FastAPI Highlights (`gl_engine/routes/fusion.py` — updated F-001/F-002)
- `GET /api/fusion/status` → now returns `"status": "degraded" | "success"` + `"read_errors": {artifact: ExceptionType}`.
- `POST /api/trigger/simulate-toss/{match_id}` → now **requires** non-empty `toss_winner` and `toss_decision ∈ {"bat","bowl","field"}` (`HTTP 422` otherwise; removed hardcoded `"India"` default).

## Frontend Contract Notes
- `frontend/src/generated/disha/` OpenAPI client is largely unused except `Configuration` in `frontend/src/saas/api.ts:1`.
- All HTTP non-OK responses surface `data.error || data.detail || data.message || "Request failed (<status>)"`.
