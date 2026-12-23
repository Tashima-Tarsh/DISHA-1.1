# DISHA-1.1 — Total Completion TODO for Human Approval

**Status:** FULL FUNCTIONAL SCOPE CONFIRMED BY USER; EXECUTION NOT YET CLAIMED COMPLETE  
**Planning baseline:** `93b763bb4ee1d189b065e3ce6e192b1daa408e42` (PR #264); re-check current main before execution.  
**Scope:** complete every T01–T21 capability. Preserve working incumbent behavior during development, but do not treat preservation/fallback as completion of a missing requested capability. Frontend is included where required for working end-to-end acceptance.  
**Purpose:** single consolidated checklist covering operational completion, trained-model provenance, the ten-stage scientific pipeline, dynamic player/delivery/venue/scenario architecture, formats, optimization and final acceptance.

## Authoritative final-completion rule

The user's goal is **all capabilities working, with no partial or unimplemented final deliverables**. This overrides any earlier wording that could be read as accepting a permanently partial/research-only in-scope feature.

- Overall status remains **IN_PROGRESS** until every T01–T21 item is implemented, connected to the real workflow, exercised with executable tests, supported by the required data/artifact, and accepted in its intended environment.
- `PARTIAL`, `NOT_IMPLEMENTED`, `RESEARCH_ONLY`, `BLOCKED`, a schema-only deliverable, a placeholder model, or an unvalidated heuristic does **not** close an in-scope task.
- Incumbent/baseline fallback is an interim safety mechanism during development and failed experiments, not a substitute for delivering the requested capability. The final implementation must expose the requested function itself and prove its behavior.
- Data-dependent tasks include obtaining approved evidence, training/fitting the actual artifact, integrating it and evaluating it. Defining a schema or writing a trainer without running it is not completion.
- If evidence or an experiment is insufficient, continue the data/model/engineering work or obtain an explicit human scope change. Never fabricate data, results, calibration, predictive skill or a passing acceptance metric.
- Completion is an evidence-based target, not a guarantee of future match results, Rank 1, profit or perfect predictions. Actual predictive metrics and prospective performance must be reported truthfully.
- Paid data/cloud compute, IAM changes and production mutation still require their specific execution approval; full functional scope approval does not silently authorize spending or deployment.

## Execution and approval boundaries

- Create an isolated branch/worktree and one reviewed PR per vertical slice. Keep the incumbent models and active bindings unchanged unless a promotion is explicitly approved.
- Write a failing acceptance test before each behavioral change; run focused tests, then the maintained full suite. Commit only reviewed source changes.
- All model selection uses chronological training/validation/test partitions, same-day grouping, frozen pre-match features, untouched final evaluation and match-cluster uncertainty. Report known-player, cold-start, excluded and fallback populations separately.
- Preserve immutable model, evidence, source, feature and manifest hashes. Record source licenses and timestamps. Missing evidence remains unknown, never fabricated.
- Engineering deployment and scientific qualification are separate evidence requirements; both are mandatory for final full-platform completion. A green CI run or better delivery log loss alone does not establish fantasy or contest-rank performance.
- No production mutation, deployment, IAM change, cloud spending, new data acquisition, private-data publication, contest entry or payment until the matching execution approval is given. Those activities remain in the full completion path, not deferred scope.
- A failed experiment remains an open implementation task with an incumbent fallback for safety. It is not silently promoted or counted as a completed capability.

## A. Baseline, operations and evidence (T01–T04)

- [ ] **T01 — Reproducible baseline and model registry.** Pin current source/deployed revisions and API contracts; rerun maintained backend/frontend checks; export the live evaluated inventory, four specialist manifests and artifact bindings. Create model cards with source/archive hashes, feature contract, chronological splits, metrics/baselines, test independence, active/rollback binding and known limitations. **Done when:** every active model/evidence/spell/FAISS object and deployment binding is traceable to a verified manifest and current source; existing test results and drift are recorded.
- [ ] **T02 — Release parity, truthful readiness and private acceptance.** Align public frontend/backend revision metadata; fix stale fixture/provider-health/readiness behavior; test authorized Cognito sign-in, private workspace, evidence upload, referenced lineup and readback without payment/contest entry. **Done when:** public smoke and exact-revision checks pass; stale/degraded data is visible; authenticated browser-to-storage acceptance is evidenced.
- [ ] **T03 — Timestamp-valid evidence contracts and acquisition.** Standardize confirmed XI/replacements, roles/credits, player selection%, C%, VC%, contest lock/cutoff, forecast, actual field/leaderboard, result and provenance schemas. Acquire/license only approved sources; implement fail-closed validation and immutable raw evidence. Include historical Dream Team frequency and player-pair/lineup co-occurrence. **Done when:** valid records reconcile to source and invalid/post-lock/missing records cannot enter scientific training; data coverage and gaps are reported.
- [ ] **T04 — Security, dependency and legacy-code cleanup.** Remediate/review pinned runtime `requests` advisories, rerun security tests, quarantine obsolete compatibility optimizers/simulators/scoring and unused generated code only after usage tracing; distinguish the live AWS service from the incomplete ECS/Fargate prototype. **Done when:** dependency findings are fixed or have a documented reachable-risk exception, no active path depends on quarantined code, and the maintained suite passes.

## B. Scientific training and validation sequence (T05–T15)

### T05 — Stage 1: Knowledge ingestion and retrieval validation

- [ ] Extend source-grounded historical ingestion and identity/cutoff controls while retaining the working FAISS service.
- [ ] Build a frozen labeled query→expected-document benchmark for exact ID, names, roles, venue, temporal constraints and no-evidence cases.
- [ ] Measure source/cutoff/identity reconciliation, Recall@k, MRR and citation correctness; publish coverage limits.
- [ ] **Gate G1a:** sampled raw-document reconciliation is exact, retrieval meets preregistered baseline-relative targets, and unsupported/no-evidence queries produce no citation.

### T06 — Stage 2 + Stage 4A: Player profiling and dynamic format-specific representations

- [ ] Implement versioned `PlayerRepresentation`: `Z[p,format,t]=f(ability,recent_form,technical_style,tactical_opportunity,venue_compatibility,opposition_matchup)` with source/sample/missingness metadata.
- [ ] Maintain separate Test/ODI/T20/T10/Hundred heads and cutoffs; permit regularized shared ability only after chronological validation proves transfer useful. Test evidence must not automatically increase T20 boundary ability.
- [ ] Backfill representations using only information available before each match/delivery; implement cold-start/population fallback and unseen-player evaluation.
- [ ] Evaluate player runs/wickets/balls-faced/fantasy predictions and P10–P90 dispersion against historical, population and incumbent baselines.
- [ ] **Gate G1b:** format-isolation and cold-start tests pass; out-of-sample player metrics and downstream ablations show preregistered benefit or the component remains a research feature.

### T07 — Stage 3 + Stage 4C: Venue profiling and adjusted venue submodels

- [ ] Build chronological hierarchical venue-phase models controlling for player quality, team strength, competition, season, innings and chase state; shrink sparse/unseen venues toward explicit baselines.
- [ ] Train/evaluate first-30-legal-ball runs/wickets and first-60 score/wicket distributions.
- [ ] Train/evaluate pace and spin wickets/economy/conceded runs; middle-over partnership survival/acceleration; death-over boundaries/wickets/extras.
- [ ] Train/evaluate first-innings totals and second-innings chase progression; evaluate toss tactical advantage without causal overclaiming.
- [ ] Fit weather/pitch effects only from aligned timestamped evidence; preserve unknown physical attributes and unobserved weather as uncertainty.
- [ ] Extend the existing player-conditioned `context_offsets.py` approach rather than treating descriptive venue aggregates as fitted truth.
- [ ] **Gate G1c:** each supported target has out-of-sample error/distribution/coverage metrics and incremental venue benefit beyond player/team/competition/season and no-venue baselines; insufficient targets remain disabled.

### T08 — Stage 4 + Stage 4B: Ball-by-ball state and joint-outcome model

- [ ] Re-evaluate exact incumbent logistic/specialist artifacts on frozen cohorts: multiclass log loss/Brier, class breakdown, reliability/calibration error and match-cluster uncertainty; select temperature/fusion on calibration data only.
- [ ] Introduce one versioned `DeliveryState` with format, competition, venue, innings, over, ball, striker, non-striker, bowler, batting hand, bowling style, runs, wickets, balls remaining, required run rate, batter balls faced, bowler workload, partnership runs, phase, sourced weather and pitch evidence plus missing indicators.
- [ ] Separate immutable pre-match features from within-match state; test no future-delivery/target-match leakage.
- [ ] Model coherent joint events `(batter_runs,extras_by_type,dismissals,fielding,legality,free_hit_next)` using the existing compound-event extractor and a validated structured target/factorization; retain the nine-event incumbent as fallback.
- [ ] Integrate the accepted representation only after replay legality and out-of-sample gates; weather/pitch remain inactive without evidence.
- [ ] **Gate G2a:** every supported raw delivery maps to exactly one joint event with no probability-mass loss; compound extras/run/wicket cases replay; structured log loss/Brier/calibration and state ablations meet the preregistered incumbent comparison.

### T09 — Stage 5: Bowling workload and captain allocation

- [ ] Extend `SpellPolicy` evaluation from next-bowler log loss to per-bowler overs MAE/RMSE, overs-bucket accuracy and phase-allocation error.
- [ ] Evaluate legal allocation coverage and cold-start bowlers; keep known-XI retrospective replay separate from unknown-XI pre-match forecasting.
- [ ] **Gate G2b:** 100% legal bowling continuations/caps, useful baseline-relative allocation predictions, disclosed exclusions and no fabricated bowler history.

### T10 — Stage 6: Batting opportunity and lifecycle

- [ ] Fit chronological batting-entry/order and participation distributions without target-match final-order leakage.
- [ ] Evaluate batting-position error/log loss, probability of batting, balls-faced MAE/RMSE/distribution coverage and dismissal/survival conditioning against lifecycle baselines.
- [ ] **Gate G2c:** known/unknown XI and order results are separate, cold-start coverage is disclosed, and accepted opportunity predictions feed the joint simulator only after baseline comparison.

### T11 — Stage 7: Joint match simulation and scale

- [ ] Wire accepted player, delivery, venue, bowling and batting artifacts into the existing sequential simulator; preserve strike rotation, next-batter entry, bowling allocation, first/second-innings dependence, fielding and aligned fantasy samples.
- [ ] Calibrate team score/wickets, winner probabilities, player outcomes, pairwise correlation/joint tails and intervals on untouched matches. Compare incumbent/candidate on identical seeded/evaluation partitions.
- [ ] Implement bounded batching and execute an actual budget-approved 300,000-trajectory run with seed, runtime/memory, convergence, ledger audit and output hash. Capacity alone is not completion.
- [ ] **Gate G3:** trajectory accounting is exact; joint score/player/interval/tail validation meets the frozen gates. Current recorded BBL conditional MAE 82.848 versus baseline 46.323 cannot be represented as acceptance.

### T12 — Stage 4D: Simulation-derived 30-scenario intelligence

- [ ] Convert the previously identified 30 scenarios into an immutable versioned registry of delivery-ledger predicates, windows, overlaps/exclusions and threshold artifacts.
- [ ] Classify every accepted trajectory; emit scenario frequencies, Monte Carlo errors and replayable ledger/scenario digests in matchday/run manifests; preserve joint-player correlations.
- [ ] Select thresholds on training data only and validate scenario occurrence and downstream fantasy/rank outcomes on untouched matches, including rare-scenario support.
- [ ] **Gate G3b:** all 30 definitions replay on real and simulated ledgers; scenario-frequency calibration/coverage meets the baseline-relative gate and no arbitrary probabilities are emitted.

### T13 — Stage 8: Fantasy ground truth and forecast calibration

- [ ] Build a versioned scorecard→official-player-points corpus across supported rules/eras, substitutions/impact rules and C/VC multipliers; keep missing official outcomes missing.
- [ ] Reconcile exact per-player/match fantasy points, then evaluate predicted fantasy MAE/RMSE, quantiles and intervals using accepted joint simulations.
- [ ] **Gate G4:** sourced scoring-rule reconciliation is exact for the covered corpus; fantasy forecast calibration is reported independently and cannot hide a failed match model.

### T14 — Stage 9: Ownership and C/VC calibration

- [ ] Use T03's qualifying pre-lock selection%, C%, VC%, complete-field and contest-lock evidence; independently verify source provenance and cutoff chronology.
- [ ] Extend chronological selection% calibration to C/VC and joint-field models; compare against frozen heuristic/identity priors with MAE/MSE/proper scores and pool/field-size strata.
- [ ] Retain the current fail-closed minimum-evidence behavior (12 qualifying matches, ≥8 training/≥4 holdout and ≥12 players/match for the existing affine selection model) or strengthen it in the preregistered protocol.
- [ ] **Gate G5:** only independently verified, sufficient chronological evidence can activate ownership calibration; otherwise explicitly retain heuristic/caller-supplied ownership and false calibration flags.

### T15 — Stage 10: Grand League walk-forward validation

- [ ] Freeze pre-lock entries, model bindings, generated/observed field evidence and optimizer settings; evaluate completed actual leaderboards without retrospective lineup edits.
- [ ] Run chronological contest cohorts comparing the same optimizer under incumbent/candidate models; measure actual rank, normalized rank, sole/tied first, top-five/top-ten/top-1% frequencies, ties/duplicates and probability Brier/log loss/reliability.
- [ ] **Gate G6:** sufficient complete forecast/result lineage supports actual cohort calibration. One leaderboard is reconciliation, not generalization; no guaranteed Rank 1, prize, ROI or uniqueness claim.

## C. Product completion (T16–T18)

- [ ] **T16 — Unified lineup/contest optimizer.** Put locks/exclusions, exposure, formations, role/team/credit rules, distinct C/VC, differentials/trumps, lineup-generation method, ownership leverage, scenario partitions and portfolio overlap behind one validated contract while retaining compatible adapters where necessary. **Done when:** independent XI legality/C/VC/credit/role/side audits pass for every method, no hidden relaxation occurs, and scenario selection/audit partitions remain independent.
- [ ] **T17 — Format and cricket-rule completeness.** Implement and validate Test fantasy/full-match support, five-ball Hundred simulation and IPL impact-replacement activation as predictive functions; keep historical replay distinct. Expand supported compound extras, dismissals, fielding and rule/season behavior where raw evidence exists. **Done when:** each supported format has explicit scoring and trajectory regression plus chronological validation; unsupported formats/rules fail closed.
- [ ] **T18 — Retraining, monitoring and rollback lifecycle.** Bind scheduled/manual retraining to source freshness and immutable candidate manifests; preserve no-auto-promotion; add drift, artifact health, forecast/result tracking, rejection/fallback and rollback procedures. **Done when:** a rehearsal proves candidate training→evaluation→review→controlled activation→rollback with exact hashes and no unauthorized production change.

## D. Final acceptance (T19–T21)

- [ ] **T19 — Prospective untouched confirmation.** Freeze all feature/model/optimizer choices and evaluation thresholds, collect a future untouched match/contest cohort, and repeat the registered evaluation. **Done when:** preregistered prospective evidence supports a scientific promotion/rejection decision; if data is unavailable the status remains pending, not passed.
- [ ] **T20 — Full operational acceptance.** After explicit deployment approval, run public and authenticated end-to-end acceptance, exact-revision/artifact checks, representative load/timeout tests, backup/readback, deployment rollback and truthful degraded-provider behavior. **Done when:** receipts bind source, deployed package, model and frontend/backend revisions; no private/payment/contest mutation is included.
- [ ] **T21 — Independent final review and registry reconciliation.** Conduct backend, ML/scientific, security and independent verification reviews; update the 300-rule registry and certification matrix only with fresh evidence; publish model cards, coverage, limitations and unresolved blockers. **Done when:** reviewers can reproduce the acceptance artifacts and every capability is accurately classified implemented/tested/deployed/research-only/partial/blocked/not implemented.

## Required evidence for every work package

- Source revision, changed files, tests and reviewer.
- Immutable input/source/model/evidence/output hashes where applicable.
- Chronological cohort definitions and forecast cutoffs.
- Baseline/incumbent comparison, covered/excluded/fallback populations and uncertainty.
- Exact acceptance result: PASS, FAIL or BLOCKED, with reason and next action.
- No unverifiable claim of predictive performance, future rank, scientific qualification or deployment parity.

## Required execution approval for the full working program

Your scope decision is recorded: **complete all T01–T21 and make every listed capability functional**. The remaining decision is authorization to execute the full program, including its external dependencies.

Reply `Approve full working program` to authorize the complete path, subject to these execution controls:

1. Start with local implementation, tests and evidence/model inventory immediately.
2. Before paid data or cloud training, present the exact provider, dataset, service, region and budget ceiling for confirmation.
3. Before production/IAM mutation, present exact resources, source/model hashes, acceptance results and rollback plan for confirmation.
4. Acquire the missing real historical player/venue/weather/fantasy/pre-lock ownership/contest data needed to turn blocked trainers into working, evaluated models; use only approved lawful sources.
5. Implement and evaluate all supported formats and venue submodels rather than silently leaving them disabled. Unknown-input behavior may remain an explicit uncertainty state, but the supported trained capability must exist and work.
6. Finish prospective evidence collection and actual contest/leaderboard evaluation as a required final gate; no paid contest entry or payment automation is implied or authorized.
7. Report progress as OPEN until its specific acceptance evidence exists. The overall response will not call the project fully working while any T01–T21 item is partial, blocked or unimplemented.

## First implementation slices after approval

1. **PR1:** baseline revision/deployment/model-inventory receipts and acceptance-matrix schema; no behavioral change.
2. **PR2:** timestamp-valid evidence schemas and negative/leakage tests using local fixtures.
3. **PR3:** frozen knowledge-retrieval benchmark and baseline report.
4. **PR4:** player-representation schema, chronological backfill and format-isolation/cold-start tests.
5. **PR5:** delivery-state/joint-event contract and raw-delivery replay tests before model retraining.
6. Continue one stage/gate at a time; do not launch every training track simultaneously.
