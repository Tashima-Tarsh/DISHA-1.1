# DISHA-1.1 — Verified System Status & AI Agent Handoff

**Verified:** `2027-01-01` (IST) · **Base `main` commit before this PR:** `f62f66d` · **Branch protection:** unchanged (`allow_force_pushes: false`, `10` required checks).

## 1. Pull Request Audit (`#1`–`#343`)
- **Total PRs:** `340` (`337` merged · `3` closed unmerged · `0` open)
- **Closed unmerged (superseded):** `#16`, `#17`, `#165`
- **Latest merged chain (`main`):**
  - `#343` (`f62f66d`) — Calibrated `clone_penalty_weight = 0.05` (15-match blind BBL Rs49 alpha sweep: `T1` avg `720.2 -> 746.9`, `Best-of-5` `757.2 -> 766.1`, `R1 VC` in 5 `3/15 -> 4/15`).
  - `#342` (`2cbc04f`) — Mandatory fail-closed `preflight_gate.py` + `infer_order_from_recent_matches()` (`66/96 -> 82/96` Top-3 accuracy across 679 BBL matches) + `analyze_fixture(..., strict_matchday_gate=True)`.
  - `#341` (`ba83458`) — `ceiling_ranker.py` (`balanced_score`, `recent_bowler_overs_guard`, `chalk_balance_adjustment`, `validate_strict_pre_cutoff`).
  - `#340` (`c208576`) — `live_order.py` (`Fixture.confirmed_batting_order`), `generated_contest.py` (`exact_ranks_1_to_10`), `cvc_portfolio_guard.py` (`build_core_rotation_portfolio`, `compare_contest_top10_ranks`).
  - `#339` (`092baa9`) — `opportunity_roles.py` (`include_unseen_role_bowlers()` under `allow_population_prior=True`).
  - `#338` (`4046cdc`) — `bbl_fielding.py`, `bbl_handedness_rules.py`.
  - `#337` (`8f0857d`) — Optional `polars`/`pandera` Hero11 validator & `Fixture` toss guard.
  - `#336` (`3e9f136`) — Weekly training IAM scoped to `models/refresh/v1/*`.
  - `#335`–`#329` — Default `regularization_c=0.05`, continuous `log10(spots)` scaling, CloudFormation/300-rule reconciliation, unified AWS history/training, 21-contest calibration refit, audit fixes.

## 2. CI & AWS Deployment Verification
- **Latest `main` CI (`f62f66d`):** Run `53174622954` — **`11/11` jobs `success`** (including `deploy-runtime`: Lambda runtime published/smoke-tested/switched, simulation worker deployed, CloudFront frontend published).
- **Earlier failed `main` run `53161651096` (`092baa9`):** Confirmed `RuntimeError: Superseded release: origin/main has advanced` (concurrency guard worked as designed when `#340` merged).
- **Live AWS readiness flags (last live invoke on `v190`/`v191`, HTTP `200`):**
  - `status`: `GRAND_LEAGUE_ENGINE_READY`
  - `player_sim_walkforward_calibrated`: `true`
  - `historical_field_model_calibrated`: `true`
  - `full_fantasy_calibrated`: `false` *(fielding/catch/run-out end-to-end calibration still open)*
  - `prospective_rank_certified`: `false` *(do not claim certified until prospective validation exists)*
  - `scientific_evidence`: `21` contests, `4,957,202` historical rank rows.
- **Note for next session:** Local AWS CLI `aws login` expired during the last local probe; GitHub Actions OIDC `deploy-runtime` succeeded cleanly. Re-run `aws login` before direct terminal AWS calls.

## 3. Non-Negotiable Rules for Any AI Agent Working on This Repo
1. **Exact ranks only:** Target **Rank `1, 2, 3, 4, 5, 6, 7, 8, 9, 10`** — never report or optimize around `"Top X%"` percentage labels.
2. **Use deployed modules, never local JS shortcuts:** Use `pipeline.py`, `opportunity_roles.py`, `live_order.py`, `ceiling_ranker.py`, `preflight_gate.py`, `cvc_portfolio_guard.py`, and `generated_contest.py` (supports `2..10,000,000` spots).
3. **Fail-closed match-day gate:** Run `enforce_matchday_preflight_gate()` (or `strict_matchday_gate=True`) — confirmed batting order (`A` & `B`), zero dropped `BOWL`-role debutants, recent-3-match bowler overs `>= 3.0`, zero future leakage, no `#1` most-cloned C/VC, XI chalk cap `<= 64%`.
4. **Rookie handling:** Pull cross-league history from `all_json.zip` (`23,700` matches) + verified Cricbuzz/Cricinfo role & style before assuming zero history; keep zero-history `BOWL` players in `bowler_ids`.
5. **No fabrication:** Never flip `full_fantasy_calibrated` or `prospective_rank_certified` to `true` without real evidence. Keep branch protection unchanged.
