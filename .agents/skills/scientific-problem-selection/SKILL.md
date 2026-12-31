---
name: scientific-problem-selection
description: Use before changing DISHA-1.1 modeling goals, portfolio constraints, or post-match failure fixes. Distills the 4 high-value principles from Fischbach & Walsh (Cell, 2024) plus a toss decision gate into concrete DISHA checks.
---

# Scientific Problem Selection (DISHA-1.1 Edition)

Adapted from Fischbach & Walsh, *"Problem choice and decision trees in science and engineering"* (*Cell*, 2024). Keeps only the 5 modules that actually improve T20 modeling and Grand League portfolio decisions; omits multi-week thesis ideation/PubMed workflows.

## 1. Optimization Function (Optimize the Real Target)
- Never rank Grand League teams by **raw AWS mean** (`600-700`). Mean finds safe cashers, not #1 in 100k-300k fields.
- Optimize **spot-tier tail ceiling (`p90`/`p95`/`p98` + `z_tail`) + `audit_rank1_blueprint()` + low `duplication_model_v3` clone%** via `gl_engine.intelligence.cvc_portfolio_guard.select_spot_portfolio`.
- Verify every rule against held-out **real Hero11 PDFs** (`emp18`, `bbl_13_full_pdfs_master`) before locking it into production.

## 2. Parameter Strategy (Fix ONE Constraint, Let Others Float)
- **Too many hard constraints = brittleness** (e.g., `SA-W vs IND-W 3rd T20I` Issue #320: forcing `same_team_cvc=True` + hard H2H XI ban + `Sekhukhune` cap dropped 8/10 winning teams).
- Fix **only proven structural guards**: no `#1 most_cloned_cvc` (`13/13` BBL R1), `C>=10% -> VC<=6%` (`3/3` BBL R1), bowler `C >= 2.8 ov`.
- Keep **team side (`SAME`/`CROSS`), small-sample H2H, and player caps flexible**.
- Run `audit_problem_constraints(...)` before locking any custom rule set; stop if it reports `OVER_CONSTRAINED_BRITTLE`.

## 3. Risk Assessment (No Multi-Miracle Stacks)
- One calculated contrarian bet wins solo; **stacking multiple miracles loses** (BBL Bottom 25% averages `0.62` sub-10% punts vs `0.27` in Top 10).
- Cap `sub10` to `1` (`<=50k`), `2` (`50k-200k`), `2` (`>200k`), and check `sub20` (`3`/`4`/`5`) against `spot_size_profile` (soft-core keeps `>=85%` of real Top-10s).
- Separate **proven data** from **unverified assumptions** (mark unknowns explicitly; never invent live XI, overs, or dew).

## 4. Toss Decision Gate (Branch Cleanly, Don't Patch Blindly)
- At T-20 toss lock, check exactly 3 binary forks before finalizing:
  1. **Dew / chase edge reported?** Down-weight 2nd-innings spinners; keep chasing batters in play.
  2. **Surprise XI / bowling-order change?** Re-verify `expected_overs >= 2.8` for every bowler `C`.
  3. **Live Hero11 `C%`/`VC%` shifted?** Re-check `most_cloned_cvc` and `C>=10% -> VC<=6%`.

## 5. Adversity Response (Fix the Loss AND Upgrade the System)
- Every losing or missed-Rank-#1 match must end with **one executable upgrade**:
  1. Record exact player-by-player gap against the real Rank #1 team (`postmatch-YYYY-MM-DD-<slug>.json` in both S3 buckets).
  2. Open a tracked issue if deferred (e.g., Issue #320) or ship one minimal tested guard PR (`ponytail` diff).
  3. Re-run the rule across all historical PDFs before promoting it to default.
