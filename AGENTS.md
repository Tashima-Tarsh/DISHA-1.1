# DISHA-1.1 — Agent Operating Contract (AWS-First Rank-1 Pipeline)

**Read this file BEFORE running any cricket prediction, lineup generation, ranking, or post-match audit.**

Single machine-readable source of truth on S3:
```
s3://disha11-cricket-data-prod/gl_research/AGENT_MANIFEST.json
```

## 1. Hard Rules (Non-Negotiable)
1. **AWS-first — never substitute a local Monte Carlo when AWS is reachable.** Call Lambda `disha-cricket-model-runtime-Handler-2WZtavKLnTpb:prod` (`ap-southeast-2`) directly. If AWS fails, report the exact error — do not silently invent local numbers.
2. **Verify the official Announced Playing XI post-toss** from **both** Cricbuzz and Hero11's `Lineup` tab (`Announced` vs `Unannounced`). Late swaps happen after toss (e.g. `L Udara` → `P Nissanka` in IND vs SL 3rd T20I, Dec 27, 2026).
3. **Never ship single-point-of-failure multi-team portfolios.** When the user plays `≤ 5` teams, require **unique `C` and `VC` across every team** (`0` shared `C/VC` slots) and include at least one underdog/alternate game script.
4. **Never stack `3+` high-ownership (`≥75%`) chalk fades** on the same team as a low-owned trump Captain (that exact bug dropped `THU vs REN` from Rank-1 contention to `32,000 / 100,000`).
5. **Both `C` and `VC` must have 2-way / ceiling paths** (AR/AR, AR/Death-Bowler, or Explosive Opener/AR). Avoid pure-batter low-ceiling VCs on bowler-heavy scripts.
6. **Log every contest immutably to S3** before lock (`prelock-YYYY-MM-DD-<slug>.json`) and after match (`postmatch-YYYY-MM-DD-<slug>.json`) under `s3://disha11-cricket-data-prod/gl_research/actual_contest_calibration/`.
7. **Always cite real limitations.** `GET models` currently marks `full_fantasy_calibrated: false` — never claim guaranteed Rank-1 win probabilities.

## 2. One-Command Runner (Works for Any Agent)
```bash
# Check AWS Lambda prod + live EC2 specialist heartbeat + calibration ledger
node scripts/aws_agent_run.mjs status

# Resolve player names -> Cricsheet hex IDs from S3 evidence.json
node scripts/aws_agent_run.mjs resolve --cohort male_T20 "Vaibhav Sooryavanshi,Varun Chakaravarthy,Tharindu Ratnayake"

# Run REAL AWS Lambda POST analyze (2026-12-26 cohort, ball-by-ball sims) + rank candidate teams
node scripts/aws_agent_run.mjs rank --fixture fixture.json --teams teams.json --out report.json

# Upload an immutable pre-lock or post-match record to S3 calibration ledger
node scripts/aws_agent_run.mjs log --kind prelock --slug ind-vs-sl --date 2026-12-27 --file prelock.json
```

## 3. Exact AWS Lambda Event Format (API Gateway REST v1)
**Important:** Do NOT send HTTP API v2 `rawPath` events — they return `404 Unknown research resource`. Always send:
```json
{
  "httpMethod": "POST",
  "pathParameters": { "proxy": "analyze" },
  "headers": { "Content-Type": "application/json" },
  "queryStringParameters": null,
  "body": "{\"research_only\":true,\"simulations\":50,\"seed\":20261227,\"allow_population_prior\":true,\"fixture\":{...}}"
}
```
Routes on `disha-cricket-model-runtime-Handler-2WZtavKLnTpb:prod` (version `137`, revision `a073f4c3bd86cf247a192b576591b20e4942829b`):
- `GET  models` — lists all 4 active `2026-12-26` cohorts (`male_T20`, `female_T20`, `male_ODI`, `female_ODI`).
- `POST analyze` — runs 2–50 ball-by-ball simulations (`xi_confirmed: true`, `batting_first_confirmed: true`, `team_a` = batting-first XI, `team_b` = bowling-first XI, canonical hex IDs from `evidence.json`). Returns `mean`, `variance`, `quantiles` (`[p10, p50, p90]`), `covariance`, `joint_statistics`, and `storage.record_id`.
- `POST score` — scores exact fantasy evidence row.
- `POST actual-result` — records matched actual contest result.
- `POST lineup` — requires Cognito user claims (`analysis_id`, `pool`, `rules`, `mode`, `ownership_weight`).

## 4. Active AWS Infrastructure (`ap-southeast-2`)
- **Archive bucket:** `disha-cricket-evidence-foundation-archive-wcey2ak5ftu1`
  - Cohorts: `models/v2/2026-12-26/{all-t20-male,all-t20-female,all-odi-male,all-odi-female}`
  - Inventory: `models/v2/2026-12-26/evaluated-inventory.json`
- **Data bucket:** `disha11-cricket-data-prod`
  - Agent manifest: `gl_research/AGENT_MANIFEST.json`
  - Calibration ledger: `gl_research/actual_contest_calibration/` (`combined-18-rank1-contests.json`, `empirical-18-calibration-receipt.json`, `prelock-*`, `postmatch-*`)
- **EC2 specialist worker:** `i-010459039afd62e45` (`disha-specialist-inference.service`)
  - Entrypoint: `/opt/disha-training/candidate-multimodel-v3/serve_multimodel.py`
  - Live heartbeat: `s3://disha11-cricket-data-prod/gl_research/runs/retraining/retrain-20261223-a975f3d-aws-full-v1/candidate-worker/live/heartbeat.json`
  - Queue: `requests/<sha256>.json` → `results/<sha256>.json`

## 5. Hero11 Validation Rules
- `11` unique players · `max_credits = 100.0` (recommended `86.0–96.0`) · `max 7` per real team
- Roles: `WK: 1–4`, `BAT: 1–8`, `AR: 1–8`, `BOWL: 1–8`
- Always verify dual-name players by credits & role (e.g. `K Mendis` at `8.5` = Kamindu Mendis vs `8.0` = Kusal Mendis).
