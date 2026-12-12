---
name: disha-cricket-research
description: Use only in DISHA-1.1 for bounded cricket research with historical scorecards, frozen validation and checkpoint comparisons.
---

# Cricket experiments

Method inspired by [karpathy/autoresearch](https://github.com/karpathy/autoresearch/tree/228791fb499afffb54b46200aca536f79142f117). This skill uses existing cricket evidence. Do not install the upstream training stack or fetch its corpus or kernels.

- Identify the target, format, competition, gender, data provenance and prediction cutoff. Require actual scorecards and verified player IDs. Keep format and gender cohorts separate. Deduplicate match IDs and exclude records whose availability postdates the prediction. Keep every match on one side of a chronological boundary. No same-day feature updates.
- Freeze model checksum, inputs, feature definitions, date windows, seed, budget, scoring version and metric before comparing. Use the incumbent checkpoint when evaluating the production model. Record sample size, missingness and uncertainty. Never treat aggregate run totals as fantasy points or rank evidence.
- For a local smoke experiment run `python .agents/skills/disha-cricket-research/venue.py` at the repository root. It compares a historical global mean with one venue-shrinkage candidate on completed 20-over first innings. It checks split integrity only. Do not replace any trained artifact.
- By default permit one baseline and one candidate, five minutes total on existing CPU capacity, no new spend, no retraining or deployment. Change one variable per candidate. Stop on time, nonfinite metrics, leakage, duplicate jobs or missing evidence. Select using validation only. Open the frozen test once for the selected method and incumbent. Log all failures. Never reset Git to discard a trial.
- For player experiments use held-out scoring MAE or a proper probability score and report per-cohort changes. For GL require the joint simulation manifest, real lineups, toss, contest constraints and independent candidate evaluation. Report unknown opponent lineups as missing. Require review before promotion.
