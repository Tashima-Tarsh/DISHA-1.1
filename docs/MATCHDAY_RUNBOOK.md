# DISHA-1.1 — Production Matchday Runbook (Phase 4)

Repeatable 3-step loop for **every match** — works for any AI agent using `AGENTS.md` + `scripts/aws_agent_run.mjs`.

## Step 1 — Pre-Toss (T−60 to T−30 min)
1. Confirm live AWS health, active `2026-12-26` cohorts, EC2 specialist worker heartbeat, and calibration ledger:
   ```bash
   node scripts/aws_agent_run.mjs status
   ```
2. Collect live Hero11 data: **all contests / spots / prize breakup**, and every player's **`Role`, `Credits`, `Sel%`, `C%`, `VC%`, `Series Pts`**.
3. Collect venue / pitch / weather / recent series form / H2H matchups (CricInclusive + Cricbuzz).

## Step 2 — Post-Toss Final Lock (T−20 to T−10 min)
1. **Dual-verify the official Announced Playing XI** on **BOTH**:
   - Cricbuzz live commentary / scorecard
   - Hero11 `Lineup` tab (`Announced` vs `Unannounced` — catch late swaps like `L Udara → P Nissanka`)
2. Resolve canonical Cricsheet hex IDs for all 22 players from S3 `evidence.json`:
   ```bash
   node scripts/aws_agent_run.mjs resolve --cohort male_T20 "Player 1,Player 2,..."
   ```
3. Build `fixture.json` (`team_a` = batting-first XI, `team_b` = bowling-first XI) and `ownership.json` (live Hero11 `Sel%`, `C%`, `VC%`, `role`).
4. **Run the REAL AWS Lambda `2026-12-26` ball-by-ball simulation + all 5 empirically calibrated Rank 1–10 gates + calibrated ownership log-fit**:
   ```bash
   node scripts/aws_agent_run.mjs rank --fixture fixture.json --teams teams.json --ownership ownership.json --sims 50 --out report.json
   ```
   - **Rule:** Do NOT manually fade top AWS-ranked low-ownership gems (e.g. `C Wickramasinghe 6.5%`, `V Viyaskanth 9.1%` in `IND vs SL` 3rd T20I).
   - **Verify `all_gates_passed: true`:**
     - Gate 1: Captain `C%` in `3.5%–18.0%` (geometric mean `8.72%`, hard floor `>=1.0%`)
     - Gate 2: VC `VC%` in `0.7%–10.0%` (geometric mean `3.92%`, hard ceiling `<20.0%`)
     - Gate 3: Avg `Sel%` `48%–64%` · `1–3` `<20%` picks · max `1` `<10%` punt
     - Gate 4: At least **1 `BAT` or `AR`** inside `C / VC`
     - Gate 5: **`0` repeated C/VC** across `≤ 5` teams
5. **Log immutable pre-lock record to S3 BEFORE match lock**:
   ```bash
   node scripts/aws_agent_run.mjs log --kind prelock --slug <slug> --date YYYY-MM-DD --file prelock.json
   ```

## Step 3 — Post-Match Archive & Calibration Update
1. Capture final user rank, points, prize, contest size, and Top-10 leaderboard.
2. Download Hero11's official `Ranking List` PDF(s) (`rank_1.pdf`, `rank_2.pdf` if >500k spots) and sync to:
   `s3://disha11-cricket-data-prod/gl_research/actual_contest_calibration/raw_pdfs_YYYY-MM-DD/`
3. Log immutable post-match record to S3:
   ```bash
   node scripts/aws_agent_run.mjs log --kind postmatch --slug <slug> --date YYYY-MM-DD --file postmatch.json
   ```
4. Re-run `build_rank1_calibrator.py` periodically to refresh `duplication_model.json` and `rank1_ev_calibrator.json` with new out-of-sample contests.
