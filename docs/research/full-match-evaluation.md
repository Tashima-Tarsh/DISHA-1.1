# ILT20 and ODI full-match evaluation — 2026-12-17

## Scope

Bounded retrospective evaluation on AWS EC2 `i-010459039afd62e45`, using frozen
phase-diagnostic ratios, eight simulations per match and seed 42. These are not
independent confirmation, fantasy qualification or production promotion.

## Responsible corrections

- Full-match research now propagates `model.match_format` to the simulator;
  the default T20 path incorrectly rejected ODI models.
- Full-match predictions now include actual simulated team-total and wicket arrays,
  with list-safe serialization. No placeholder wicket metrics are used.
- Phase-adjusted delivery exposes the underlying model feature index required by
  attack selection and preserves the underlying artifact contract.
- ODI cohort selection uses source `team_type=international`, not variable event
  names. ILT20 accepts the source name `International League T20` and alias `ILT20`.

## Results

| Cohort / metric | Original | Phase-adjusted | Empirical mean baseline |
|---|---:|---:|---:|
| ILT20, 8 matches, Team A total MAE | 112.109 | 33.531 | 27.109 combined totals |
| ILT20, Team B total MAE | 117.234 | 28.859 | 27.109 combined totals |
| ILT20, Team A wicket MAE | 5.719 | 1.406 | 2.141 combined wickets |
| ILT20, Team B wicket MAE | 4.688 | 2.469 | 2.141 combined wickets |
| ODI, 8 matches, Team A total MAE | 224.703 | 39.063 | 71.297 combined totals |
| ODI, Team B total MAE | 259.688 | 71.547 | 71.297 combined totals |
| ODI, Team A wicket MAE | 5.672 | 1.219 | 2.141 combined wickets |
| ODI, Team B wicket MAE | 5.797 | 2.797 | 2.141 combined wickets |

ILT20 adjusted Team A totals: bias +10.22 runs, Team B bias +23.64 runs.
ODI adjusted Team A totals: bias −0.09 runs, Team B bias +47.27 runs.

The adjusted ODI Team B MAE is approximately tied to the simple empirical mean
baseline. ILT20's small retrospective subset also does not demonstrate superiority
over that baseline. The phase correction substantially reduces the original model's
large score/wicket biases, but it is not evidence of calibrated full-match or
fantasy performance.

## Evidence

- ILT20: `s3://disha11-cricket-data-prod/gl_research/quality_audits/20261217/ilt20-full-match-evaluation.json`
  SHA-256 `ade9d2a7a5a957679fba13bf8e5e70560e4e6cf7cbeeeefd96afef22000d2494`.
- ODI: `s3://disha11-cricket-data-prod/gl_research/quality_audits/20261217/odi-full-match-evaluation.json`
  SHA-256 `57bbee0579fc3c402dfcd7f33c8aec3584181ecfdd63c42242a4d0f250cb40c5`.

One ILT20 and two ODI candidate fixtures were excluded explicitly for missing
baseline coverage or incomplete innings. No player substitution, wrong-format
simulation or fabricated result was used.

## Remaining gates

- Larger chronological full-match cohorts with a matched empirical baseline,
  cluster-level uncertainty and independent final confirmation.
- Actual full-match team totals, wickets, chase behavior and interval coverage.
- Official fantasy roles, credits and independently verified historical points.
- No model promotion from these retrospective smoke results.
