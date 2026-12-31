# DISHA-1.1 — Agent Operating Contract (AWS-First Rank 1–10 Pipeline)

**Read this file BEFORE running any cricket prediction, lineup generation, ranking, or post-match audit.**

Single machine-readable source of truth on S3 (`v1.4.8+`):
```
s3://disha11-cricket-data-prod/gl_research/AGENT_MANIFEST.json
```

Empirical Hero11 calibration dataset (`4,918,198` parsed / `4,957,202` reported real rows across `21` contests / `20` fixtures; `99.21%` coverage; `17` universal Cricsheet phase cohorts fitted):
```
s3://disha11-cricket-data-prod/gl_research/actual_contest_calibration/duplication_model_v3.json
s3://disha11-cricket-data-prod/gl_research/actual_contest_calibration/rank1_ev_calibrator_v4.json
s3://disha11-cricket-data-prod/calibration/v1/contest-calibration-receipt.json
s3://disha11-cricket-data-prod/calibration/v1/calibrated_phase_priors_v2.json
s3://disha11-cricket-data-prod/gl_research/actual_contest_calibration/raw_pdfs_2026-12-27/
```

Calibration evidence scopes (runtime verifies the packaged model populations; S3 receipt and agent manifest must be reconciled at deployment):
- `player_sim_walkforward_calibrated: true` (`30` chronological matches, `76.6%` P10–P90, MAE `32.59`)
- `historical_field_model_calibrated: true` (`21` Hero11 PDF contests / `20` fixtures / `4,918,198` parsed [`4,957,202` reported] rows, retrospective LOMO: duplication `v3` AUC `0.9111`, Rank `v4` Top-100 AUC `0.7370`, Top-10 AUC `0.7679`)
- `total_paired_prelock_postmatch_in_s3: 16` (`10` confirmed-XI/caller-attested Dec 14–30 + `6` pre-toss Dec 15–26)
- `prospective_reconciliation_reported: true`: earlier receipt reports 10 confirmed-XI/caller-attested pairs; this is not independent, held-out probability validation. Earlier Dec 14–21 runs lacked live pre-lock ownership; historical ROI `-47.48%` across `27` entries.
- `prospective_rank_certified: false`, `full_fantasy_calibrated: false`: paired receipts and retrospective fits do not establish prospective rank probabilities. Full historical rank CDF: 4,957,202/4,957,202 rows in 21 contests across 20 fixtures; distinct from the 4,918,198 fit rows.

## 1. Hard Rules & 5 Empirically Calibrated Rank 1–10 Gates
1. **AWS-first — never substitute a local Monte Carlo when AWS is reachable.** Call Lambda `disha-cricket-model-runtime-Handler-2WZtavKLnTpb:prod` (`ap-southeast-2`). If AWS fails, report the exact error.
2. **Verify the official Announced Playing XI post-toss** from **both** Cricbuzz and Hero11's `Lineup` tab (`Announced` vs `Unannounced`). Late swaps happen after toss (e.g. `L Udara` → `P Nissanka` in IND vs SL 3rd T20I).
3. **Gate 1 — Captain `C%` band:** **`3.5% – 18.0%`** (warn `< 1.0%` / `1.0–3.5%` / `> 18%`; hard-reject only `< 0.25%` blind punts). Across `4.09M` real teams (`17` contests), **`16/17` R1 winners were `>= 1.0%`**, and **`1/17` (`HUR vs STA` `M Spoors 0.33%`, `205` pts)** was sub-1% — do NOT blindly ban verified promotion/all-round slate-breakers.
4. **Gate 2 — Vice-Captain `VC%` band:** **`0.7% – 10.0%`** (warn `< 0.7%` / `10–20%`; hard-reject `>= 20.0%` VC — `0/17` R1 winners). R1 `VC%` geometric mean `3.51%`, median `5.02%`. Always put the **lower-ownership leveraged leg at VC, NOT C**.
5. **Gate 3 — Chalk-Anchor Core:** target team avg **`Sel%` `32% – 68%`** (R1 median `54.23%`, Top-10 median `57.20%`) · **`0–4` `<20%` picks** · warn at **`2` `<10%` punts** (`3/17` real R1 winners carried `2`: `IND_vs_SL_3rd`, `SIX_vs_HEA`, `STA_vs_HEA`), hard-reject **`>= 3`**. Never triple-fade `>= 75%` chalk on a trump-C team (`THU vs REN` failure mode).
6. **Gate 4 — Role-Pair Guardrail:** require **at least one `BAT` or `AR` inside `C / VC`** (reject double-pure-bowler `C + VC` unless extreme bowler-dominance override is explicitly passed).
7. **Gate 5 — Portfolio Independence:** across `≤ 5` teams, require **`0` repeated `C/VC` slots** and include at least one alternate match script.
8. **Immutable S3 Logging:** log `prelock-YYYY-MM-DD-<slug>.json` BEFORE lock and `postmatch-YYYY-MM-DD-<slug>.json` AFTER match under `s3://disha11-cricket-data-prod/gl_research/actual_contest_calibration/`. (`total_paired_prelock_postmatch_in_s3: 16` [`10/10` confirmed-XI/caller-attested + `6` pre-toss], reconciliation reported only; prospective probability not certified.)


9. **Role-Bias & Batting-Order Guardrails (Added post-`HUR vs STA` `2026-12-29`):** Run `checkRoleBiasDiagnostic` on every AWS simulation — warn loudly whenever `|avg(BOWL) - avg(BAT)| > 15.0` pts (in `HUR vs STA` `400`-sim, AWS gave `BOWL 64.94` vs `BAT 37.46` = `+27.5` pt skew vs real 40-match BBL `+6.1` pt gap). Always pass **`batting_order_mode: "listed"`** from Hero11 `Past Lineup` when confirmed (matchday context is date-selected: v1 for earlier replays, v2 through 2026-12-21 for fixtures from 2026-12-29; batting order defaults to `historical`). Note: `female_T20` cohort is `as_of: 2026-12-15`.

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
Routes on `disha-cricket-model-runtime-Handler-2WZtavKLnTpb:prod` (live `v174+`, `ceb1c21+`; updated in `AGENT_MANIFEST.json` after each deploy):
- `GET  models` — lists all 4 active `2026-12-26` cohorts (`male_T20`, `female_T20`, `male_ODI`, `female_ODI`).
- `POST analyze` — runs 2–50 ball-by-ball simulations (`xi_confirmed: true`, `batting_first_confirmed: true`, `team_a` = batting-first XI, `team_b` = bowling-first XI, canonical hex IDs from `evidence.json`).
- `POST score` / `POST actual-result` / `POST lineup` (Cognito required for `lineup`).

## 4. Active AWS Infrastructure (`ap-southeast-2`)
- **Archive bucket:** `disha-cricket-evidence-foundation-archive-wcey2ak5ftu1` (`models/v2/2026-12-26/{all-t20-male,all-t20-female,all-odi-male,all-odi-female}`)
- **Data bucket:** `disha11-cricket-data-prod` (`gl_research/AGENT_MANIFEST.json`, `gl_research/actual_contest_calibration/`)
- **Simulation worker:** `disha-cricket-simulation-worker:prod` (verified version `49+`, revision `ceb1c21+`)
- **Frontend:** `https://disha1-1.thenitishkr.in` (`release.json` published revision `f2c7254abff28ab90e3ceb9349a80342f90af163`)
- **EC2 specialist worker:** `i-010459039afd62e45` (`disha-specialist-inference.service`, `/opt/disha-training/candidate-multimodel-v3/serve_multimodel.py`)

## 5. Hero11 Rules
- `11` unique players · `max_credits = 100.0` (empirical BBL Top-10 sweet spot **`84.0–90.0 cr`**, leaving `10–16 cr` unused) · `max 7` per real team · `WK: 1–4`, `BAT: 1–8`, `AR: 1–8`, `BOWL: 1–8`.

## 6. Verified 13-PDF BBL Upgrade, 13-Tool MCP Server & Deferred Items (`2026-12-31`)
- **14 full 99%-parsed BBL PDFs (`2,423,432` real Hero11 teams) + `STR vs STA` (`15` R1s):** archived in both S3 buckets at `gl_research/actual_contest_calibration/bbl_14_full_pdfs_master_2026-12-31.json` and `bbl-15match-profit-and-filter-autopsy-2026-12-31.json`. Rules live in `gl_engine/intelligence/cvc_portfolio_guard.py` and `docs/MATCHDAY_RUNBOOK.md`: avoid `#1 most_cloned_cvc` (`15/15`), `C>=10% -> VC<=6%` (`15/15`), mix `SAME`/`CROSS` C/VC (`6/13` BBL R1 & `68/128 = 53.1%` Top-10 were cross-team), empirical wide soft-core (`MEGA_100K`: `avgSel 32–68%`, `sub10<=2`, `sub20<=4`, `chalk70>=1`, `joint<=2.5%` → `130/140 = 92.9%` selector survival / `119/140 = 85.0%` incl. `avgSel` vs old `22/140 = 15.7%`), soft `dup_v3` EV divisor `1/(1+clone_prob)` (no hard clone veto), `max_player_exposure=0.80` (`<=4/5`), `>= 2.8 ov` bowler C, and no hard small-sample H2H XI veto.
- **Any-agent MCP server (`python -m gl_engine.aws_research_mcp`):** **13 tools** (7 AWS warehouse tools + 6 pure-stdlib GL/guard tools, `enforce_chalk_floor=True` default). See `docs/AWS_CRICKET_MCP.md`.
- **Skills:** `.agents/skills/scientific-problem-selection/SKILL.md` (with executable `audit_problem_constraints()` gate), `grill-me` (pre-lock decision check, MIT), `ponytail`, `karpathy-guidelines`, `disha-execution`, `disha-cricket-research`.
- **Deferred / open tracking:** SA-W 3rd T20I female dew adjustment & `disha-cricket-model-training` (`GENDER=male` hardcoded, legacy `models/v1/`) — see GitHub Issue `#320`; BBL `14/14` PDFs archived (`STR_vs_STA` full PDF still pending Hero11 export); dead `legacy_bbl/`, `research_skills/`, and 3 orphan `gl_engine/` modules purged.
