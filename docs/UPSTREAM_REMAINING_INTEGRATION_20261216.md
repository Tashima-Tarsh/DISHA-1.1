# Remaining upstream integration record — 2026-12-16

Base revision: `3e4e772590ff83eb0dcc4d272fc554e5f6fdb270` (merged PRs #126–#128).
This record separates native implementation, equivalent-capability verification,
licence restrictions and deployment. It does not certify predictions or contests.

Ponytail is installed under `.agents/skills/ponytail/` with its MIT licence and
applied as a minimal-change engineering prompt. It is not an automated integration
service. No upstream packages, submodules or model APIs were added.

## Verification

- `.venv/bin/python -m pytest -q tests intelligence_tests`: **874 passed, 2 skipped**.
- `python -m pytest -q intelligence_tests/test_aws_research_mcp.py`: **4 passed**.
- Frontend `npm run build && npm run lint`: passed.
- Historical evidence artifact `/tmp/kilo/cricstats-historical-verification-v1.json`:
  1,024 IPL matches before 2024-01-01, 703 players and 113,443 ordinary chase states.
- Team rating artifact `/tmp/kilo/upstream-team-ratings-ipl-v1.json` was superseded
  after a same-day batching defect was repaired. It is a research baseline only.
- Score baseline artifact `/tmp/kilo/cricket-score-baseline-ipl-v1.json`: 220
  chronological holdout matches; current-run-rate MAE 26.75 versus training-mean
  MAE 37.31. These are not calibrated model-performance claims.
- Repaired research artifact `/tmp/kilo/corrected-t20-candidate-feature-names-v1.json`:
  SHA-256 `c393080a323e01f774951195e0e7f367eebbacd7ea37c7d3535eeccd8f350853`.
  Original booster retained immutable; exact training dataset checksum and 20-row
  prediction parity verified. Candidate remains not promoted.
- Cricbuzz discovery: `UNAVAILABLE`, DNS resolution failure for the upstream host.
- Production before this PR: public `/api/health` returned HTTP 200, revision
  `1b96774e8cc297f58ac3ec03766f8c5c4b5702bf`, `RESEARCH_ONLY`. This is not
  verification of this change's deployment, authentication or persistence.

## Repository results

| Original source | Implementation | Existing equivalent verified | Native source / tests | Restriction |
|---|---|---|---|---|
| https://github.com/MuhammadAsad29/CricIQ | YES | YES | `intelligence/lightgbm_adapter.py` feature-name rebinding; existing chronological delivery model/simulator | MIT. Upstream neural/random-row model not imported. Candidate remains research-only. |
| https://github.com/mavaali/cricket-mcp | YES | YES | `observed_analytics.py`, `observed_research_mcp.py`, existing `aws_research_mcp.py` | Licence undetected. Independent historical MCP only; no arbitrary SQL/live odds. |
| https://github.com/patilamay/cricstats | YES | YES | `observed_analytics.py` | Licence undetected. Observed aggregates, not live provider freshness. |
| https://github.com/codophobia/CricketScorePredictor | YES | YES | `score_baselines.py` | Licence undetected. Chronological baseline only; no row-split neural model. |
| https://github.com/Pranav-by/Cricket_Match_Prediction | NO | YES | Existing delivery model/simulator; `test_delivery_training.py`, `test_corrected_simulator_integration.py` | Licence undetected. Random delivery split/current-match aggregates are leaky; not imported. |
| https://github.com/ctford/wicketworm | NO | YES | Existing format-aware simulator and accounting tests | MIT. Upstream wicket-sharing heuristic is not accepted as player-rate truth; no simulator source imported. |
| https://github.com/Viraj97-SL/CricOracle2026 | YES | YES | `datasets_2026.py`, `test_wicket_oracle.py` | Licence undetected. Independent heuristic is explicitly uncalibrated; no trained WPA claim. |
| https://github.com/gmalbert/cricket | YES | YES | `team_ratings.py`, `test_team_ratings.py` | Licence undetected. Transparent chronological baseline, not a promoted predictor. |
| https://github.com/Yathxrth/CricPredict | NO | YES | Existing `intelligence/player_models.py`, ball simulator and optimizer; full regression | Licence undetected. UI/API/provider wrappers and untested metrics not imported; no new local model. |
| https://github.com/pradeepverms/CricketBrain-AI | NO | YES | Existing simulator/evaluation | Licence undetected. No Gemini key; advertised accuracy and hard-coded probability model rejected. |
| https://github.com/kpandeymabglesh-1224/cricket-match-simulator | NO | YES | Existing `ball_simulator.py`, dismissal/fielding models and accounting tests | Licence undetected. Uniform 3D/outcome sampling not promoted; no code imported. |
| https://github.com/Akai333/fantasy-cricket-xgboost | NO | YES | Existing point-in-time feature/adaptive testing and LightGBM candidate | Licence undetected. In-sample notebook model and current-match aggregate leakage not imported. |
| https://github.com/chanzer0/NFL-DFS-Tools | YES | YES | Independently rewritten `dfs_distribution_copula.py`, `dfs_contest_simulator.py`; contest regressions | No upstream licence file detected. Prior port lineage is a provenance limitation. Outputs are unverified scenarios, not certified payouts/ROI. |
| https://github.com/himmatsgrewal/pitchnama | YES | YES | Existing provider isolation, chronological validation, conditional tests and simulation | MIT. Repo URL/owner is a misattribution to a ChatGPT/LLM app; no LLM source/API added. Predictions remain untested. |
| https://github.com/sarthak213/Doosra | NO | NO | No implementation derived from restricted source | Custom source-visible licence prohibits copying, derivative/competing use and model training. Owner review required. |
| https://github.com/vkamboj07/cricket-analysis | NO | NO | No implementation claimed | Requested URL returned HTTP 404. Alternate lookalike repository is not established as the same source. |

## PR/deployment boundary

Only the listed implementation and test files plus Ponytail installation and this
record belong to this change. Existing `.worktrees` content is excluded. No source
files from unlicensed repositories or Doosra were copied. PR and merge references
are recorded in the pull request, not prefilled here. Production synchronization,
authenticated research execution, persistence and frontend behavior require a
separate post-merge verification of the deployed revision.
