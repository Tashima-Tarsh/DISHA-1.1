# PR161 phase diagnostic reproduction and chronological evaluation — 2026-12-17

## Scope

Executed on existing AWS EC2 `i-010459039afd62e45`, region `ap-southeast-2`,
from merged revision `ed247c20b63af637a8e62daf58bf5f8f1dea04c3`.
The phase diagnostic remains a retrospective development experiment. No model
was promoted and no production scientific certification is claimed.

## Artifact binding corrections

- ILT20 diagnostic uses generic male-T20 model SHA-256
  `52ab99b95648756c5a70207b7ef63e524dfe114a6954c9a25666b658860230c1`, not the
  newer ILT20-specific model `9a929882...`.
- ODI diagnostic model SHA-256
  `f1bbc00b3f18c2c7106960f6a24ec23fee6864e4cdd9319a2fe94a25993fe88f` matches
  the evaluated ODI inventory.
- Phase artifact SHA-256:
  `75f7cfaf7def528e503ecb97a1a39faacf682ffbb1243c5896b3396a8dba066b`.
- Existing PR161 smoke medians were verified in SSM:
  ILT20 279 -> 174; ODI 485 -> 292.5 (32 trajectories each).

The archived smoke fixtures contain players absent from the evaluated model's
historical evidence (`Rohan Mustafa`, `WA Young`). Automatic identity/workload
resolution therefore fails closed. The exact original workload bindings are not
preserved in the repository/S3, so the smoke medians are not claimed independently
reproduced. No player was silently substituted and no new cold-start coefficients
were invented.

## Chronological frozen-ratio evaluation

No ratios, temperatures or coefficients were refitted. The evaluator computes
original and phase-adjusted probabilities from the same delivery contexts,
preserves free-hit semantics and reports match-cluster paired intervals.

| Cohort | Matches | Deliveries | Original log loss | Adjusted log loss | Original Brier | Adjusted Brier |
|---|---:|---:|---:|---:|---:|---:|
| ILT20, 2023-01-01 to 2026-12-17 | 159 | 36,430 | 1.7014687 | 1.5849562 | 0.7543453 | 0.7326079 |
| Men's ODI, 2023-01-01 to 2026-12-17 | 485 | 251,606 | 1.3711697 | 1.3014395 | 0.6481503 | 0.6297979 |
| Men's ODI, post-2026-12-04 | 14 | 7,266 | 1.3196474 | 1.2661161 | 0.6204948 | 0.6075426 |

Corrected adjusted-minus-original paired match-bootstrap intervals:

- ILT20 log loss: `[-0.12299496, -0.11052944]`.
- ILT20 Brier: `[-0.02320433, -0.02028764]`.
- ODI log loss: `[-0.07228483, -0.06712925]`.
- ODI Brier: `[-0.01944041, -0.01726831]`.

The broader history overlaps the diagnostic's development scope. These are
retrospective evaluations, not untouched independent confirmation. The small
post-cutoff ODI cohort is also insufficient for scientific qualification.

Evidence:
- `s3://disha11-cricket-data-prod/gl_research/quality_audits/20261217/ilt20-historical-phase-evaluation-corrected.json`
- `s3://disha11-cricket-data-prod/gl_research/quality_audits/20261217/odi-historical-phase-evaluation-corrected.json`

An initial log-loss bootstrap sign error was caught by a regression test and
corrected. The corrected reports above replace the earlier sign-reversed output.
Free-hit handling was also explicitly tested; the adjusted distribution cannot
restore wicket probability on free hits.

## Remaining scientific gates

1. Recover or supply the exact workload/identity bindings for the smoke fixtures.
2. Reserve genuinely untouched future ILT20 and ODI matches for a frozen
   full-match evaluation with simple empirical baselines.
3. Measure venue/matchup effects only on disjoint development/confirmation data;
   descriptive PR161 artifacts are not proof of improvement.
4. Full-match totals, wickets, extras, chase behavior and fantasy scoring require
   separate chronological validation before any promotion.
