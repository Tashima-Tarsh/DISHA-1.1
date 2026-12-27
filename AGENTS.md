# DISHA-1.1 — Agent Operating Contract (AWS-First Rank 1–10 Pipeline)

**Read this file BEFORE running any cricket prediction, lineup generation, ranking, or post-match audit.**

Single machine-readable source of truth on S3 (`v1.1.0`):
```
s3://disha11-cricket-data-prod/gl_research/AGENT_MANIFEST.json
```

Empirical Hero11 calibration dataset (`2,652,951` clean real teams across `13` contests; `16+` raw PDFs archived):
```
s3://disha11-cricket-data-prod/gl_research/actual_contest_calibration/empirical-15-matches-full-pdfs-2026-12-27.json
s3://disha11-cricket-data-prod/gl_research/actual_contest_calibration/raw_pdfs_2026-12-27/
```

## 1. Hard Rules & 5 Empirically Calibrated Rank 1–10 Gates
1. **AWS-first — never substitute a local Monte Carlo when AWS is reachable.** Call Lambda `disha-cricket-model-runtime-Handler-2WZtavKLnTpb:prod` (`ap-southeast-2`). If AWS fails, report the exact error.
2. **Verify the official Announced Playing XI post-toss** from **both** Cricbuzz and Hero11's `Lineup` tab (`Announced` vs `Unannounced`). Late swaps happen after toss (e.g. `L Udara` → `P Nissanka` in IND vs SL 3rd T20I).
3. **Gate 1 — Captain `C%` band:** **`3.5% – 18.0%`** (hard-reject `< 1.0%` C; warn `1.0–3.5%` / `> 18%`). In `2.65M` real teams, **`0 / 13` Rank-1 winners had `< 1%` C** and **`7 / 13` were in `3–10%` C**.
4. **Gate 2 — Vice-Captain `VC%` band:** **`0.7% – 10.0%`** (hard-reject `>= 20.0%` VC). Always put the **lower-ownership leveraged leg at VC, NOT C**.
5. **Gate 3 — Chalk-Anchor Core:** target team avg **`Sel%` `48% – 64%`** · **`1–3` `<20%` picks** · max **`1` `<10%` punt**. Never triple-fade `>= 75%` chalk on a trump-C team (`THU vs REN` failure mode).
6. **Gate 4 — Role-Pair Guardrail:** require **at least one `BAT` or `AR` inside `C / VC`** (reject double-pure-bowler `C + VC` unless extreme bowler-dominance override is explicitly passed).
7. **Gate 5 — Portfolio Independence:** across `≤ 5` teams, require **`0` repeated `C/VC` slots** and include at least one alternate match script.
8. **Immutable S3 Logging:** log `prelock-YYYY-MM-DD-<slug>.json` BEFORE lock and `postmatch-YYYY-MM-DD-<slug>.json` AFTER match under `s3://disha11-cricket-data-prod/gl_research/actual_contest_calibration/`.

## 2. One-Command Runner (Works for Any Agent)
```bash
# Check AWS Lambda prod + live EC2 specialist heartbeat + calibration ledger
node scripts/aws_agent_run.mjs status

# Resolve player names -> Cricsheet hex IDs from S3 evidence.json
node scripts/aws_agent_run.mjs resolve --cohort male_T20 "Vaibhav Sooryavanshi,Varun Chakaravarthy"

# Run REAL AWS Lambda POST analyze (2026-12-26 cohort) + rank & validate teams against all 5 gates
node scripts/aws_agent_run.mjs rank --fixture fixture.json --teams teams.json --ownership ownership.json --out report.json

# Log immutable pre-lock or post-match record to S3 calibration ledger
node scripts/aws_agent_run.mjs log --kind postmatch --slug ind-vs-sl --date 2026-12-27 --file postmatch.json

# Run local regression tests proving all 5 gates block historical errors
node scripts/test_aws_agent_gates.mjs
```

## 3. Exact AWS Lambda Event Format (API Gateway REST v1)
**Do NOT send HTTP API v2 `rawPath` events** (they return `404 Unknown research resource`). Always send:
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
- `POST analyze` — runs 2–50 ball-by-ball simulations (`xi_confirmed: true`, `batting_first_confirmed: true`, `team_a` = batting-first XI, `team_b` = bowling-first XI, canonical hex IDs from `evidence.json`).
- `POST score` / `POST actual-result` / `POST lineup` (Cognito required for `lineup`).

## 4. Active AWS Infrastructure (`ap-southeast-2`)
- **Archive bucket:** `disha-cricket-evidence-foundation-archive-wcey2ak5ftu1` (`models/v2/2026-12-26/{all-t20-male,all-t20-female,all-odi-male,all-odi-female}`)
- **Data bucket:** `disha11-cricket-data-prod` (`gl_research/AGENT_MANIFEST.json`, `gl_research/actual_contest_calibration/`)
- **EC2 specialist worker:** `i-010459039afd62e45` (`disha-specialist-inference.service`, `/opt/disha-training/candidate-multimodel-v3/serve_multimodel.py`)

## 5. Hero11 Rules
- `11` unique players · `max_credits = 100.0` (recommended `86.0–96.0`) · `max 7` per real team · `WK: 1–4`, `BAT: 1–8`, `AR: 1–8`, `BOWL: 1–8`.
