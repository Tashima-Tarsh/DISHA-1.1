# DISHA-1.1 — Wired Rank #1–10 Matchday Runbook

Repeatable 6-step loop for **every match** — built from `20` Hero11 Rank/Team PDFs (`4,857,202` rows), `17` universal Cricsheet phase cohorts, and post-match lessons through `2026-12-30` (`SCO vs THU`, `SA-W vs IND-W`).

## Step 1 — Pre-Toss Data Pull (T−60 to T−30 min)
1. Check live AWS health (`prod` Lambda + S3 manifest):
   ```bash
   node scripts/aws_agent_run.mjs status
   ```
2. Pull live Hero11 **contest sizes + entry fees** (`₹49 / 1L`, `₹5 / 1L–5L`, `₹19 / 50k`), and all players' `Role / Credits / Sel% / C% / VC%`.
3. Pull Cricbuzz venue/pitch/weather report + prior series Rank #1–10 PDF patterns.

## Step 2 — Post-Toss Confirmed-XI Lock (T−20 to T−10 min)
1. Dual-verify the **official Announced Playing XI**, toss decision, and **listed batting order** on **BOTH** Cricbuzz and Hero11 `Lineup` tab.
2. Resolve exact Cricsheet hex IDs for all 22 players from S3 `evidence.json`.

## Step 3 — Live AWS Ball-by-Ball Sim (`200–400` worlds)
- Use the match's exact cohort from the **17 universal phase cohorts** (`BBL`, `FEMALE_T20_FM`, `IPL`, `SA20`, `ILT20`, etc.) + `20-w` Elo + order/pressure profiles.
- Run role-bias check (`|avg(BOWL) - avg(BAT)| <= 15.0` pts) and verify projected **expected overs** per bowler (flag any 1–2 over part-timer).

## Step 4 — Full `22×22` Covariance & Ceiling Scoring (NOT mean!)
- Route all candidates through `gl_engine/intelligence/bbl_gl_joint.py` (`mu@w + z_tail * sqrt(w@cov@w)`).
- Never rank by `mean (600–700)`. Rank by **`P90` / `P95` / `P98` / `MAX` ceiling + `P(score >= target_cutoff)` + `22×22` covariance tail score**.
- Calibrated Dream Team / Rank #1 ceiling zones (`walkforward-calibration-2026-12-30.json`):
  - `BBL`: `min 763 · median 1,136 · max 1,422` (`winning_score_mae 220.6`)
  - `FEMALE_T20_FM`: `min 916 · median 1,103 · max 1,325` (`winning_score_mae 215.5`; 2nd T20I `R1 = 1,302–1,316`)

## Step 5 — Separate Best-of-5 Pack PER Spot Size (`select_spot_portfolio`)
Call `gl_engine.intelligence.cvc_portfolio_guard.select_spot_portfolio(candidates, spots, entry_fee_inr=..., expected_overs=...)` **separately for each contest**:
- **`SMALL_MID` (`<= 50k`):** `avgSel 36–68%`, `max_sub10 <= 1`, `max_sub20 <= 3`, `min_chalk70 >= 1`, `max_joint_cvc <= 3.0%`, soft clone warn `> 45%`, target `p90`
- **`MEGA_100K` (`50k–200k`, e.g. `₹49 1L`):** `avgSel 32–68%`, `max_sub10 <= 2`, `max_sub20 <= 4`, `min_chalk70 >= 1`, `max_joint_cvc <= 2.5%`, soft clone warn `> 35%`, target `p95` (`130/140 = 92.9%` selector survival; `119/140 = 85.0%` with `avgSel` band, vs old `22/140 = 15.7%`)
- **`SUPER_MEGA_200K_PLUS` (`> 200k`, e.g. `₹5 2.6L–5L`):** `avgSel 30–68%`, `max_sub10 <= 2`, `max_sub20 <= 5`, `min_chalk70 >= 1`, `max_joint_cvc <= 2.0%`, soft clone warn `> 25%`, target `p98`
- **Soft `dup_v3` EV divisor & exposure cap:** `clone_prob` divides rank score by `1 + clone_prob` (never hard-vetoes solo winners — `14/15` BBL R1s were solo); `max_player_exposure=0.80` caps any single player at `<= 4/5` teams.
- **Hard captain overs guard (`audit_captain_overs`):** blocks `C` on any `BOWL` with `expected_overs < 2.8` (fixes the `2026-12-30 SCO vs THU` `Chris Green` 1-over C miss).
- **Zero repeated C/VC pairs & unique captains** across the 5-team pack.
- **Verified across `14` full 99%-parsed BBL PDFs (`2,423,432` real Hero11 teams):**
  - **NEVER pick the #1 most-cloned C/VC pair** (`14/14` BBL Rank #1s avoided it; `108/110` Top-10; median best rank `#18,775`).
  - **Mix `2–3` SAME-team + `2–3` CROSS-team C/VC** (`6/13` BBL R1 & `68/128 = 53.1%` BBL Top-10 were cross-team; `8/10` SA-W 3rd T20I Top-10 were cross-team).
  - **If `C% >= 10%`, force `VC% <= 6%`** (`3/3` high-C BBL R1s followed this).
  - **Keep `4–6` chalk (`>=70%`) players & `84.0–90.0 cr` (`10–16 cr` unused; 30/30 Top-10 matched)** (`avgSel 48–62%`, `sub20 1–3`, `sub10 0–1`).
  - **At least 1 `BOWL` or `AR` in C/VC** (`11/13 = 84.6%` BBL R1s).
  - **No hard XI veto from small-sample H2H** (`Wolvaardt + Renuka` hit `6/10` SA-W 3rd T20I Top-10) — H2H is a soft tie-breaker only.

- **Problem-selection gate (`.agents/skills/scientific-problem-selection/SKILL.md`):** run `audit_problem_constraints(...)` before lock to confirm no brittle hard locks (`same_team_cvc`, small-sample H2H veto, raw-mean ranking, or `sub10 >= 3`).

## Step 6 — Pre-Lock S3 Archive & Post-Match Capture
1. Upload locked teams to **both** S3 buckets before match lock.
2. After match, pull live Hero11 results (official dot-inclusive points, closing `Sel%/C%/VC%`, exact ranks, Rank #1 score) and PDFs, grade all teams, and update `postmatch-YYYY-MM-DD-<slug>.json`.
