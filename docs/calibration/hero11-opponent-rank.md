# Hero11 full-row opponent rank calibration

The released artifact `gl_engine/data/hero11_full_opponent_rank.json` is built
from the archived ranked-XI exports (all clean rows, no case-control subsampling).
The paired HEA–STR lock-number join takes precedence over the rank-only PDF.
Source receipts carry S3 keys, versions where available, download checksums,
row coverage, and extraction/alias reconciliation details.

Two distinct historical evaluations are performed:

* **Empirical rank CDF.** For every ranked entry, retain the ordered captain,
  vice-captain, XI, and competition rank. Fit exposure-corrected rank events at
  ten absolute and percentile thresholds. Select model shrinkage inside each
  leave-one-fixture-out training set; the two contests on one fixture are never
  split across train and test.
* **Opponent-field rank replay.** Reconstruct a relative linear score ordering
  from the ranked XI and tie constraints. Check the ordering against the raw
  ledger before fitting a rank-cutoff correction; absolute fantasy point cutoffs
  require independent point evidence. Rake a new opponent field on the observed
  XI support and evaluate against every archived ranking. Use nested fixture
  holdout to decide which rank-cutoff corrections improve over the raw field.

The optimizer preserves raw scenario ranks, exact rank-one ties, and sole-first
semantics. Supported historical rank corrections and CDF rates are separate
scoring and audit fields, not calibrated future winning odds. Rank-only exports
do not establish actual pre-lock ownership, independent new-fixture performance,
or complete historical credits/role constraints. Those are distinct evidence
requirements; the production prospective gate remains false.

## Reproduce on the existing AWS training host

Use the authorized AWS role and the project's training environment. Install the
PDF geometry dependency (`PyMuPDF==1.28.2`) in an isolated environment. Run from
`scripts/` with a new private scratch directory; raw PDFs and row arrays must not
be committed to GitHub.

```bash
python build_hero11_full_rank_calibration.py --parser refit_20contests_ec2.py --work "$WORK/fast"
python replay_hero11_opponent_rank.py --work "$WORK/fast" --joined-only
python build_hero11_full_rank_calibration.py --parser hero11_rank_archive_sources.py --work "$WORK/precise"
python finalize_hero11_rank_release.py --fast "$WORK/fast" --precise "$WORK/precise" --output "$WORK/final"
python build_hero11_full_rank_calibration.py --parser refit_20contests_ec2.py --work "$WORK/final"
python replay_hero11_opponent_rank.py --work "$WORK/final"
python finalize_hero11_rank_release.py --fast "$WORK/fast" --precise "$WORK/precise" --output "$WORK/final" --publish
```

The publication command writes a SHA-256-keyed immutable S3 artifact, verifies
the readback, and prints a release receipt. It does not overwrite existing
training input files. The exact fast parser deployed for this run matches the
repository's `scripts/refit_20contests_ec2.py` apart from a UTF-8 BOM (remote
SHA-256 `473a0df8e48ecd0a4e25d027ca48d17272f68902b583c6e67381366948b368b9`).

## Release evidence (2026-12-30)

* 4,857,202 / 4,857,202 entries, all 20 contests / 19 fixtures.
* The HEA–STR exact Team/Ranking PDF join reconciled 210,941 / 210,941 locks,
  with no unmatched rows.
* 19 contests reproduce the archived rank and tie ordering. Three of those
  have reconstructed scores anchored to separately captured player points.
* ADKR–DC contributes all 146,909 actual ranks to the observed rank CDF.
  It is excluded from the score-to-rank correction: an identical ordered XI
  occurs at multiple ranks (16 entries), and removing that conflicting XI
  still leaves inconsistent equal-rank score constraints. This is an observed
  source inconsistency, not a missing-PDF assumption.
* Source selection and replay receipt: SSM command
  `8d1d6bff-a441-4abe-8644-a8ace761de80`.
  The separate contradiction audit returned from command
  `59ce2da7-2700-4e03-99a9-0b4f7416f092`. The removal-only diagnostic
  is command `593ca43f-1cce-4bd7-a7f0-45ed0a426ad9`.
* Immutable S3 model:
  `gl_research/actual_contest_calibration/full-opponent-rank/0b9c89a0dd906df876f0ab56e7928c21d7a0b2fa7fc1d0d21c68478df3dba560.json.gz`
  (version `.3JIY2ZnoIMzKRl_U6ujjOZwROYc8a6y`).
