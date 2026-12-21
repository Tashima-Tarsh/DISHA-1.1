# T20 Bayesian and quantum-inspired research: 2026-12-21

This is an optional authenticated research runtime, **not a promotion** of the active
player simulator. No physical quantum device, accuracy guarantee, actual contest
rank calibration, or independently verified platform roster is claimed.

Sources: West & Harrison, *Bayesian Forecasting and Dynamic Models*
(Springer DOI 10.1007/b98971); Silver, *The Signal and the Noise* (Penguin);
Combarro & González-Castillo, *A Practical Guide to Quantum Machine Learning and
Quantum Optimization* (Packt); Nannicini, *Quantum Algorithms for Optimizers*
(SIAM DOI 10.1137/1.9781611978766). These informed original mathematical
implementations; no copyrighted full-book text or fine-tuning corpus was copied.

Evidence (AWS):
- s3://disha11-cricket-data-prod/gl_research/runs/t20-full-player-calibration/20261221-v1/
- s3://disha11-cricket-data-prod/gl_research/runs/t20-bayes-quantum-inspired/20261221-v1/

The frozen snapshot contains posterior states, measured metrics and the original
S3 manifest SHA-256. Prior research simulated 117 matches (40 trajectories each);
62 matches fitted the discounted residual model and 55 previously exposed 2026
matches evaluated it. This is development evaluation, not independent confirmation.
Male score MAE 29.835 → 29.076; female 36.753 → 33.255; player MAE 35.688 →
35.585 and 35.770 → 35.248. Male wicket MAE worsened. The QUBO historical
research objective improved, but actual reconstructed unmultiplied points fell
on average 5.873. No actual contest rank calibration.

## Authenticated API

GET /private/t20/bayes-quantum returns the evidence snapshot.

POST /private/t20/bayes-quantum accepts research_only=true, gender, match_date
(on or after 2026-01-01), sample_model=PRE2025_GENDER_FREQUENCY_ALPHA100_RESEARCH,
22 distinct players (id, prior_role), and player_samples (40 rows x 22).
Optional team_totals and wickets are 40 x 2. Input samples are caller-attested;
the source simulator uses pre-2025 frozen pooled gender frequency, alpha=100,
prior-inferred roles, and reconstructed points. Do not pass unrelated live
production forecasts to this endpoint.

Optional rules provide credit_budget, max_per_side, role_limits (WK/BAT/AR/BOWL
min/max), captain_multiplier, vice_multiplier, source, optional min_credits,
max_credits or exact_credits. Each player must additionally supply role, side,
credits, and source. Exactly two source-listed elevens required. The constrained
XI objective is max(mean - 0.002 variance); all feasible 11-player subsets are
evaluated. C/VC is an exact 110-pair conditional search on the winning XI, not
a global joint XI/CVC optimization. No ownership model or actual rank estimate.
qaoa_probe=true runs an 8-qubit CPU statevector diagnostic on a reduced instance,
not the full platform-constrained problem. No QPU is required.

## Reproduce offline on AWS

Set DISHA_T20_COHORT_DIR to the frozen archive directory, DISHA_T20_CALIBRATION_OUTPUT
and DISHA_T20_BAYES_OUTPUT to new versioned output directories. Run
scripts/run_t20_chronological_calibration_v1.py male, female, summary
in that order; scripts/run_t20_bayes_qubo_research_v1.py; then
scripts/run_t20_qaoa_research_v1.py. The exact source archive fingerprints,
original scripts and reports remain in S3. Use the pinned simulator revision
e565ac9c0add76c9514c687bb7b45972a2816515 for reproduction. The new scripts differ
from the originals only in portable path configuration.
