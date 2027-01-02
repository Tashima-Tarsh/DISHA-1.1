# DISHA historical replay mission — execution tracker

Source: attached 12-stage scientific replay mission. Status is evidence-based, not aspirational.

## Deployment follow-up

- [x] Finish PR #346 CI, merge it, and align the weekly scheduler to its merge revision (`634015e1`, production v196).
- [x] Merge/deploy PR #347; production v198, frontend and weekly scheduler are aligned to `42f2873`. Expanded evidence worker returns Vidler 5/120 observed and 4/96 full-length.
- [~] DNS intentionally skipped at operator request; no DNS changes made.
- [ ] Replacement-roster and replay-runner follow-up is local pending PR/CI; production remains v198 until an accepted release.

## Scientific replay mission

- [x] 1. Inventory accessible historical S3 inputs and create the SHA-256 evidence manifest. 15,637 objects in three scoped buckets; 31 PDF files (29 unique contents) native-text extracted; 60 prelock/postmatch records audited and three future-contaminated prelock-labelled records excluded.
- [~] 2. Reconstruct eligible matches' pre-lock information and verify cutoff/leakage boundaries. New 2027-01-02 run binds model/evidence cutoffs, source hashes, roster validation and scoring exclusions; it is explicitly retrospective, not prospective pre-lock.
- [x] 3. Run current-model inference for a bounded post-cutoff cohort and freeze protocol/predictions separately from observed points. Four supported BBL fixtures, 88 players, 50 trajectories per fixture; D/L and retired-out fixtures excluded.
- [x] 4. Compare current replay and frozen shrinkage against reconstructed points. Raw MAE 37.187; shrinkage MAE 36.780. Two fixtures improve and two worsen. Archived platform points/leaderboards remain separate and are not substituted by reconstruction.
- [x] 5. Produce match-by-match root-cause analysis with sample sizes and uncertainty. Paired match delta -0.407 MAE, bootstrap CI95 [-1.630,+0.395]. All 16 actual >=100-point performances are below 100 predicted points under both methods.
- [x] 6. Run one-component-at-a-time ablations: source roster, confirmed batting order, fixed shrinkage and bounded portfolio policies. Confirmed-order/shrinkage remains mixed development evidence; exposure cap alone was rejected.
- [~] 7. Implement only evidence-supported repairs without changing calibration certification gates. Replacement membership now requires a unique delivery-consistent orientation; replay runner and immutable protocol are source-controlled in the pending branch. No performance-model promotion.
- [ ] 8. Evaluate baselines, previous/current/improved systems on a genuinely untouched prospective final holdout. Current four-match cohort is post-cutoff retrospective and may overlap archived forensic evidence; it is not final independent proof.
- [x] 9. Publish scientific artifacts to `s3://disha11-cricket-data-prod/gl_research/runs/historical-replay/20270102-postcutoff-replay-v1/` with SHA-256 metadata and independent reproduction.
- [x] 10. Produce updated scorecard, remaining gaps and independent acceptance report in `postcutoff-scientific-report.{json,md}`.

Current evidence: replacement-role validation is repaired and a reproducible four-fixture retrospective evaluation is archived. Extreme-performance recall remains unresolved, shrinkage is not a universal improvement, and no rank-certification or model-promotion claim is made.
