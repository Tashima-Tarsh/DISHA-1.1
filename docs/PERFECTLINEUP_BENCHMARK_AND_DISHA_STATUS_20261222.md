# DISHA-1.1 — Public feature benchmark and implementation status

**Retrieved:** 2026-12-22 (UTC)
**Project:** DISHA-1.1
**Purpose:** Engineering reference and gap inventory only; this is not an endorsement, reverse-engineering report, or predictive-performance claim.

## Public-source findings

The nine requested URLs were fetched directly, without authentication or circumvention. Each returned HTTP 200 HTML with the same page title, **“PerfectLineup | Service Discontinuation Notice”**, and `robots: noindex`; none returned the requested page's substantive feature description. The notice says the website and mobile application will be discontinued effective **2027-01-01** and that the website remains available through **2026-12-31**. Therefore, feature names below are derived only from the supplied URL paths. No product mechanics, equations, platform rules, or performance claims were verifiable.

| Public URL (retrieved 2026-12-22) | Permitted record of what was accessible | Candidate mathematical benchmark (DISHA engineering analogy only) |
|---|---|---|
| https://www.perfectlineup.in/custom-team-builder | Discontinuation notice only; feature page content unavailable. | Constrained XI optimization against a separately sourced contest-rule set. |
| https://www.perfectlineup.in/player-battle | Discontinuation notice only; feature page content unavailable. | Pairwise player comparison with uncertainty and sample-size disclosure. |
| https://www.perfectlineup.in/match-batting-order | Discontinuation notice only; feature page content unavailable. | Player-to-position assignment under uncertain batting order. |
| https://www.perfectlineup.in/all-player-overview | Discontinuation notice only; fields and calculations unavailable. | Evidence-indexed player feature matrix with filters and explicit missingness. |
| https://www.perfectlineup.in/grand-and-small-league-teams | Discontinuation notice only; feature page content unavailable. | Joint-outcome portfolio selection with constraints and diversity evaluation. |
| https://www.perfectlineup.in/pl-labs | Discontinuation notice only; experiments and data unavailable. | Reproducible experiments with frozen chronological evaluation. |
| https://www.perfectlineup.in/cheat-sheet | Discontinuation notice only; fields and calculations unavailable. | Evidence-backed decision table with dated provenance. |
| https://www.perfectlineup.in/additional-features | Discontinuation notice only; no feature list was accessible. | Not inferable from the generic URL path. |
| https://www.perfectlineup.in/blog/dominate-your-fantasy-league-with-perfectlineup-preferred-player-feature | Discontinuation notice only; blog body and preference semantics unavailable. | Optional preference/lock constraints, evaluated separately from predicted player points. |

The candidate benchmarks are our own generic engineering formulations, not assertions about PerfectLineup's implementation. HTTP success confirms retrieval of the notice only. No archived pages, login, hidden endpoints, or proprietary software were accessed or copied.

## Combination-space reference

For a 22-player pool, unconstrained combination counts are:

| Selection | Count | Arithmetic |
|---|---:|---|
| Pairs | 231 | C(22,2) |
| Triples | 1,540 | C(22,3) |
| Four-player groups | 7,315 | C(22,4) |
| Five-player groups | 26,334 | C(22,5) |
| Unconstrained XIs | 705,432 | C(22,11) |
| XI plus ordered, distinct captain/vice-captain | 77,597,520 | C(22,11) × 11 × 10 |

These are raw combinatorial counts, not counts of legal platform lineups. Current optimizer paths require caller-supplied role, credit, side, eligibility, multiplier, and source data; actual legality remains conditional on those inputs. The joint optimizer processes XI candidates in bounded blocks (up to 20,000) and scores bounded candidate shortlists against scenario samples. It does not allocate a single all-lineups-by-all-scenarios matrix.

## Rule-level implementation status

Status meanings: **VERIFIED_COMPLETE** means this repository has an exercised implementation for the stated bounded behavior; it does not mean predictive calibration or external platform validation. **PARTIAL** means a relevant component exists but the requested full behavior is not integrated, evidenced, or qualified. **NOT_IMPLEMENTED** means no qualifying runtime behavior was verified. **FAILED** means an observed check failed. **BLOCKED** means required data, authority, or access is unavailable. Status is scoped to DISHA's current runtime, not legacy modules that are not called by it.

### Player intelligence

| Requested component | Implementation | Runtime | Test | Evidence / limitation |
|---|---|---|---|---|
| Individual batter-bowler battles | PARTIAL | PARTIAL | PARTIAL | `gl_engine/intelligence/player_profiles.py`, `gl_engine/matchup_engine.py`; historical pair evidence exists, but not every requested context is verified in the active T20 joint report. |
| Handedness and bowling-style matchups | PARTIAL | PARTIAL | PARTIAL | Matchup code and player style fields exist; completeness and chronological calibration are not demonstrated for the active runtime. |
| Captain-specific bowling deployment | PARTIAL | PARTIAL | PARTIAL | Bowling spell/workload modules exist; captain-conditioned deployment has no verified end-to-end evaluation in `research_match`. |
| Expected batting order and bowling allocation | PARTIAL | PARTIAL | PARTIAL | `pipeline.py` uses opportunity estimates from historical evidence; inferred opportunities are not independently verified or fully calibrated. |
| Phase-specific performance | PARTIAL | PARTIAL | PARTIAL | Phase models exist but phase-specific player estimates are not uniformly active in the runtime path. |
| Venue and pitch performance | PARTIAL | PARTIAL | PARTIAL | Venue/pitch inputs exist; learned venue/pitch effects are not uniformly active or validated. |
| Historical Dream Team frequency | NOT_IMPLEMENTED | NOT_IMPLEMENTED | NOT_IMPLEMENTED | Legacy code computes simulated Dream Team appearance, but no timestamp-valid historical frequency is implemented in the active path. |
| Credit-adjusted performance | PARTIAL | PARTIAL | PARTIAL | Credit-normalized summaries exist; current platform-sourced credits and a chronological comparison are not guaranteed. |
| Match involvement and opportunity coverage | PARTIAL | PARTIAL | PARTIAL | `evidence.py` and the joint simulator track identity/opportunity coverage; coverage is not proof of player fantasy calibration. |

### Correlation engine

| Requested component | Implementation | Runtime | Test | Evidence / limitation |
|---|---|---|---|---|
| Pearson correlation | VERIFIED_COMPLETE | VERIFIED_COMPLETE | VERIFIED_COMPLETE | Computed from aligned 22-player joint draws in `joint_statistics.py`; invoked by `pipeline.research_match`; `test_joint_statistics.py`, `test_pipeline.py`. Descriptive, not calibrated. |
| Spearman correlation | VERIFIED_COMPLETE | VERIFIED_COMPLETE | VERIFIED_COMPLETE | The active joint report uses average-tie ranks. This PR adds a nontrivial tied-rank regression case that distinguishes average ranks from ordinal ranking. |
| Covariance matrix | VERIFIED_COMPLETE | VERIFIED_COMPLETE | VERIFIED_COMPLETE | Sample covariance (`ddof=1`) is returned by joint statistics and the simulation pipeline; uncertainty/calibration is not implied. |
| Nonlinear dependencies | PARTIAL | PARTIAL | VERIFIED_COMPLETE | `distance_correlation` is implemented and tested (`intelligence_tests/test_t20_all_working.py`), with a bounded deterministic subsample; it is not emitted for each pair by the standard joint report. |
| Conditional correlations by venue, toss, innings, phase, pitch, and weather | PARTIAL | PARTIAL | PARTIAL | `conditional_pair_report` accepts a caller-supplied scenario mask; the six requested context strata are not automatically produced or fully evaluated. |
| Joint upper-tail probabilities | VERIFIED_COMPLETE | VERIFIED_COMPLETE | VERIFIED_COMPLETE | Pair threshold exceedance counts/probabilities are reported when every player threshold is supplied; scenario-based only. |
| Joint lower-tail probabilities | VERIFIED_COMPLETE | VERIFIED_COMPLETE | VERIFIED_COMPLETE | This PR adds pairwise joint below-threshold counts/probabilities and passes explicit lower thresholds through local and AWS analysis request handling. |
| Batter-bowler dismissal timing conflicts | PARTIAL | PARTIAL | PARTIAL | Delivery simulation models dismissals; no validated pair-level timing-conflict report is integrated. |
| Batting opportunity conflicts | PARTIAL | PARTIAL | PARTIAL | Opportunity allocation is modeled from evidence; no dedicated validated pair-level conflict output is integrated. |
| Bowling workload conflicts | PARTIAL | PARTIAL | PARTIAL | Historical bowling weights are used; pair conflict effects are not independently calibrated. |
| Partnership synergy | PARTIAL | PARTIAL | PARTIAL | Joint outcomes preserve simulated dependence, but no independently validated partnership-synergy estimator is recorded. |
| Bowler-wicketkeeper and bowler-fielder synergy | PARTIAL | PARTIAL | PARTIAL | Fielding events and wicketkeeper inputs exist in simulator paths; no complete pair-specific synergy evaluation is evidenced. |

### Combination, lineup, evaluation, and contest

| Requested component | Implementation | Runtime | Test | Evidence / limitation |
|---|---|---|---|---|
| 22-player pool legality: eligibility, roles, credits, side/team constraints | PARTIAL | VERIFIED_COMPLETE | VERIFIED_COMPLETE | `bbl_gl_joint.optimize_joint` enforces caller-supplied eligibility, role bounds, credits, and side cap; `intelligence_tests/test_bbl_gl_joint.py`. External platform truth/current rules are caller-sourced and unverified. |
| Candidate pruning and bounded/vectorized scoring | VERIFIED_COMPLETE | VERIFIED_COMPLETE | PARTIAL | Joint optimizer uses 20k XI blocks, vectorized feasibility/scoring, and a bounded shortlist; no load/scale benchmark is recorded here. |
| Strong, weak, negative, conditional, and trump combinations from joint outcomes | PARTIAL | PARTIAL | PARTIAL | Joint-scenario scoring and descriptive pair/trump helpers exist; they are not qualified as a complete conditional combination strategy. |
| Expected points and covariance | VERIFIED_COMPLETE | VERIFIED_COMPLETE | VERIFIED_COMPLETE | Per-player expected values and covariance are derived from aligned scenario samples in the active report. |
| Joint ceiling and failure probabilities | PARTIAL | PARTIAL | PARTIAL | Pairwise threshold events are supported; calibrated complete-lineup ceiling/failure estimates are not demonstrated for every runtime path. |
| Historical co-occurrence | NOT_IMPLEMENTED | NOT_IMPLEMENTED | NOT_IMPLEMENTED | No sourced, date-safe player-pair/lineup Dream Team co-occurrence evaluation was verified. |
| Preferred, locked, and excluded players | PARTIAL | PARTIAL | PARTIAL | Separate CP-SAT/lineup paths support some exclusions/preferences; they are not integrated as a complete control contract into the joint-scenario optimizer. |
| Player exposure, formation preferences, and lineup diversity | PARTIAL | PARTIAL | PARTIAL | Existing multi-lineup optimizer supports exposure/overlap controls in a separate path; full joint-scenario combination is not verified. |
| Prediction-, recent-performance-, and historical-Dream-Team lineup generation | PARTIAL | PARTIAL | PARTIAL | Related predictors/backtests exist, but the three methods are not exposed and chronologically compared as one frozen evaluation. |
| Chronological method comparisons | PARTIAL | PARTIAL | PARTIAL | Chronological evaluation machinery exists; a specific three-method lineup comparison is not evidenced. |
| Separate player, captain, vice-captain, and joint-lineup ownership | PARTIAL | PARTIAL | PARTIAL | Joint optimizer accepts separate marginal fields and reports completeness; joint ownership cannot be inferred from marginals and no calibrated joint ownership estimator is verified. |
| Complete lineups vs contest fields; estimated result and uncertainty | PARTIAL | PARTIAL | PARTIAL | Runtime can compare with timestamped observed fields or explicitly generated fields and labels results as estimated/conditional; calibration and complete field coverage are not established. |
| T20 training/simulation/scoring/CP-SAT/AWS end-to-end integration | PARTIAL | PARTIAL | PARTIAL | T20 research simulator, dated fantasy scorer, CP-SAT lineup APIs, joint optimizer, and AWS research Lambda each exist. The new lower-tail statistic is integrated with local simulation and AWS analysis; full controls are not unified across training, CP-SAT, and AWS. |

## Changes in this integration PR

- Added explicit pairwise joint lower-tail probabilities and conditional lower-tail rates to the existing aligned-draw report; upper-tail reporting remains unchanged.
- Passed optional lower thresholds through `research_match`, `analyze_fixture`, and both AWS analysis routes (`analyze` and `matchday`). Every player must have an explicit finite threshold when a threshold map is supplied; no values are inferred.
- Added tests for a nontrivial tied-rank Spearman case, lower-tail counts/threshold validation, and AWS route propagation/rejection. Pearson, Spearman, covariance, distance correlation, conditional-mask statistics, triple statistics, and combination counts already existed on the refreshed `origin/main` base; this PR does not claim to add them.

These are descriptive summaries of submitted/simulated draws. Monte Carlo sample size does not establish empirical or predictive calibration. Conditioning on all requested match contexts, platform-rule verification, and unified lineup preference/exposure controls remain open work.

## Verification record

| Evidence | Result |
|---|---|
| Pre-change red test on `origin/main`: `python -m pytest -q intelligence_tests/test_joint_statistics.py::test_joint_pairs_derived_from_aligned_draws` | Failed as expected with `TypeError`: the aligned joint report did not accept `lower_thresholds`. |
| Focused regression set: `python -m pytest -q intelligence_tests/test_joint_statistics.py intelligence_tests/test_pipeline.py intelligence_tests/test_format_runtime.py intelligence_tests/test_t20_joint_statistics.py intelligence_tests/test_t20_all_working.py` | **25 passed**. |
| Expanded integration regression set: `python -m pytest -q intelligence_tests/test_joint_statistics.py intelligence_tests/test_pipeline.py intelligence_tests/test_format_runtime.py intelligence_tests/test_t20_joint_statistics.py intelligence_tests/test_t20_all_working.py intelligence_tests/test_bbl_gl_joint.py intelligence_tests/test_research_records.py intelligence_tests/test_match_workspace.py intelligence_tests/test_aws_research_mcp.py` | **51 passed**. |
| AWS lower-tail handler test: `python -m pytest -q intelligence_tests/test_format_runtime.py::test_handler_forwards_lower_thresholds` | **2 passed** on the refreshed `origin/main` base; both routes forward thresholds, and invalid maps return HTTP 400. |
| AWS MCP gate: `python -m pytest -q intelligence_tests/test_aws_research_mcp.py` | **4 passed** on current base; this tests MCP, not the research-runtime handler. |
| Full suite: `python -m pytest -q` | **BLOCKED at collection**: 31 test modules fail to import because `ortools`, `faiss`, and `hypothesis` are absent. No dependencies were installed. |
| Live authorized AWS deployment verification | **BLOCKED**: AWS identity was available, but no AWS region is configured in the operator environment. No region was guessed and no deployment was attempted. |