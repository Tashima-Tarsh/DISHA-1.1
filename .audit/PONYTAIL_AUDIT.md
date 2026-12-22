# Ponytail full-codebase audit (2026-12-22)

Method: AST import scan of all 708 python modules; grep across py/yml/toml/json/frontend/infra for dynamic references; entrypoint check (web_app routers, CLIs, Lambda handlers, tests, pyproject distributions).

## Implemented & wired (keep)
- gl_engine package: 272 py files, ZERO orphan modules inside gl_engine (every module imported by live code, a test, or is an entrypoint).
- Live paths: local FastAPI (web_app routers), Cognito match workflow (DynamoDB/S3), cloud Lambda research runtime, intelligence pipeline (delivery model + simulator + CP-SAT), frontend (local + cloud modes).
- Separate distributions installed/tested by CI: dream11-edge, edgeforge (compat packages, not routers).
- scripts/ (~60 files): operator CLIs (train/evaluate/fetch/audit) - entrypoints by design, not dead.

## Demo / stale / unreferenced — deleted in this PR
- gl_engine/gl_sl_optimizer.py (415 lines): zero references repo-wide; its min_diffs/max_overlap params were never added as CP-SAT constraints (stored only). DELETED.
- gl_engine/intelligence/bowling_spells.py (237 lines): zero code importers; superseded by spell_intelligence.py. DELETED (+ registry string fixed, regenerated).

## Kept deliberately (looks dead, is not safe to delete blind)
- gl_engine/intelligence/scenario_simulator.py (14 lines): retired-demo stub that raises RuntimeError; test_pr208_audit_regressions guards it. Deleting requires deleting its guard test - skipped (ponytail: not worth the risk).
- legacy_bbl/ + legacy scorers: tested compatibility paths (tests/test_optimizer.py targets legacy_bbl). Divergent from gl_engine scoring - flagged, not deleted.
- gll_optimizer.py: optimize() retired but JointGrandLeagueOptimizer still imported by match_intelligence. Kept.
- unique_engine.py / ownership_leverage_model.py: live callers (teams, routes/optimization, portal) despite fabricated-default smells. Flagged for a follow-up hardening PR, not deleted blind.

## Known duplication (report-only, needs owner decision)
- 3 lineup optimizers with different C/VC semantics (ortools CP-SAT [live], unique_engine [live], gll joint [partially retired]).
- 2 scoring stacks (official_scoring [live] vs legacy c11_fantasy_scoring [divergent]).
- correlation_engine now empirical; legacy_bbl.correlation_matrix is the heuristic one tests touch.

## Addendum from deep wiring audit (subagent, same session)
- Frontend: CloudWorkspace.tsx + most legacy components (CricketIntelligencePlatform, ProductionDashboard, FantasyTeamStudio, MatchCentre) are NOT imported by App/SaaSApp - dead UI tree shipped in repo; generated OpenAPI client unused except its Configuration type. Deletion candidate, needs build verification first (not deleted blind).
- Launchers: 5 ways to start the same app (web_app.py main, cli --portal, run_server.py, start_server.bat, Docker CMD) with port drift 8000/8001. Consolidate to web_app.py.
- Dead-end chain: match_intelligence.py (no route/Lambda caller) is sole consumer of gll_optimizer + monte_carlo_simulator - sealed dead branch, deletion candidate with its tests.
- Branch-new wiring fixed: player_styles.apply_styles now called in intelligence/pipeline.research_match (handedness reaches simulator opt-in features); matchday_news remains library+script until a route consumes it - flagged, not hidden.
- 4 scorers / 8 optimizers / 7 simulators / 4 matchup stacks coexist; only ORTools+official+BallByBall are canonical-live. Consolidation is an owner decision (see Duplication section).

## Tier deletions executed (second deep audit, verified per-file before rm)
Deleted 23 files (~3,100 lines): Tier1 retired stubs (scenario_simulator, pipeline_integration, cascading_opportunities, cricketdata_api) + their guard-test lines; Tier2 zero-reference orphans (xithsense_integration, backtesting, competitor_model, bounded_llm_nudger, live_tracker, multi_agent_consensus, scenario_templates, player_evidence, phase_calibration, tail_report, portal_fixtures); Tier4 dead-end chain (match_intelligence, gll_optimizer, monte_carlo_simulator + its sole test); Tier5 leftovers (edgeforge live_store, legacy_bbl feature_engineer, dream11-edge loader + ball_model). Kept: wt20_registry (live fail-closed), edgeforge/migration (word refs only - kept conservatively), dream11-edge relock/watcher (referenced by cli/config).
Correction: earlier "ZERO orphans in gl_engine" claim was wrong - the first AST scan counted parent-package imports. This audit supersedes it.
Remaining candidates (not deleted): legacy_bbl tree + research_skills/top10 (test-only/research provenance, owner decision), frontend dead tree + generated client (16k lines, needs build check), Tier8 fabricated defaults in live unique_engine/data_fusion/portal (fix-forward, behavior-changing).
