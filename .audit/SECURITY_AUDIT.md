# Security Audit

Static pattern scan run across production directories (`gl_engine/`, `infra/`, `frontend/`, `scripts/`, `edgeforge/`, `dream11-edge/`) excluding test/fixture files + live AWS/GitHub control checks.

## Automated Secret & Dangerous-Call Scan Results
| Category | Hits | Verdict |
|---|---:|---|
| AWS Access Keys (`AKIA...`) | 0 | **PASS** |
| Private Key blocks | 0 | **PASS** |
| GitHub tokens (`gh[pousr]_...`) | 0 | **PASS** |
| Hardcoded JWT literals | 0 | **PASS** |
| Hardcoded password/secret assignments | 0 | **PASS** |
| `subprocess(..., shell=True)` | 0 | **PASS** |
| `pickle.load(s)` | 0 | **PASS** |
| Unsafe `yaml.load` | 0 | **PASS** |
| TLS `verify=False` | 0 | **PASS** |
| `eval`/`exec` | 1 (comment only: `research_graph.py:6`) | **PASS** |
| Dynamic SQL identifier interpolation | 1 (`dream11-edge/edge/db.py:53`) | **FIXED (F-005)** |
| `TODO`/`FIXME`/`HACK`/`PLACEHOLDER` in prod | 0 | **PASS** |

## Auth, CORS & Request Hardening
- `gl_engine/web_app.py:32-71`: fails closed if `CRICKET_ENV=production` lacks `CRICKET_ADMIN_TOKEN`; forbids wildcard CORS in production; enforces `1 MB` request cap, `240 req/min` IP limiter, security headers.
- `infra/aws/research_runtime_handler.py:87-100`: `100 KB` body cap, rejects `NaN`/`Infinity`, validates base64 strictly, requires auth on specialist ensembles and linked forecast records.
- `gl_engine/aws_research_mcp.py:22-69`: strict ISO date & ID regex, SigV4 signing, no redirects, `2 MB` response cap.
- Mutating routes verified: `match_workflow.py` (`7/7`), `teams.py` (`3/3`), `routes/fusion.py` (`4/4`), `routes/matches.py` (`3/3`), `routes/optimization.py` (`/teams/save`), `api_v1.py` (`8/11`; remaining 3 are stateless compute).

## Cloud Security Findings
- **PASS:** All 3 cricket S3 buckets have all 4 Public Access Block settings `true`.
- **PASS (repaired Dec 30):** `disha-cricket-weekly-training-SchedulerRole-djPyvtokguMI` inline policy `CandidateRefresh` includes `codebuild:BatchGetBuilds` (4 historical CloudWatch errors were from `2026-12-24T20:39:56Z`).
- **P0 BLOCKER (GitHub Governance):** `Tashima-Tarsh/DISHA-1.1` is **public** with **no branch protection** (`HTTP 404`) and **no rulesets** on `main`, while `push` to `main` deploys directly to AWS production via OIDC.
- **Note:** Semgrep CLI is not installed locally; this audit used custom AST/regex scanning + live AWS IAM/S3 checks.
