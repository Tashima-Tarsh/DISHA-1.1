# DISHA historical replay mission — execution tracker

Source: attached 12-stage scientific replay mission. Status is evidence-based, not aspirational.

## Deployment follow-up

- [x] Finish PR #346 CI, merge it, and align the weekly scheduler to its merge revision (`634015e1`, production v196).
- [~] DNS intentionally skipped at operator request; no DNS changes made.

## Scientific replay mission

- [ ] 1. Inventory accessible historical S3 inputs and create the SHA-256 evidence manifest. **IN PROGRESS:** 15,637 objects catalogued in three scoped buckets; 31 PDF files (29 unique byte contents) found. Native PDF extraction running. Contest prelock/result/leaderboard eligibility audit pending.
- [ ] 2. Reconstruct each eligible match's pre-lock information and independently verify cutoff/leakage boundaries.
- [ ] 3. Run the production inference path for eligible matches and freeze predictions before results.
- [ ] 4. Compare frozen forecasts against actual points, results and verified leaderboards where available.
- [ ] 5. Produce match-by-match root-cause analysis with sample sizes and uncertainty.
- [ ] 6. Run counterfactual and one-component-at-a-time ablation experiments.
- [ ] 7. Implement only evidence-supported repairs without changing calibration certification gates.
- [ ] 8. Evaluate baselines, previous/current/improved systems on an untouched chronological holdout.
- [ ] 9. Write the 15 requested scientific evidence artifacts to a new versioned S3 research run.
- [ ] 10. Produce the final scorecard, remaining gaps and independent acceptance report.

Current evidence: no complete historical replay run, no measured before/after improvement, and no new rank-certification claim has been produced for this mission.
