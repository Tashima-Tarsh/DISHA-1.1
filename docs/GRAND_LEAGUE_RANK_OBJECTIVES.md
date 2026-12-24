# Grand League rank objectives and scenario evidence contract

This document covers the local, evidence-bound implementation in
`gl_engine/intelligence/`. It is an engineering contract, not historical contest
calibration, a deployed AWS capability, or a Rank 1 guarantee.

## Separate contest objectives

`rank_walk_forward.cutoffs(N)` is the shared definition for both generated and
observed contest fields. Competition rank is `1 + number of opponents with a
strictly higher score`, so ties are not silently discarded.

| Objective | Event | Output band |
|---|---|---|
| Unique Rank 1 | Rank 1 with no tied opponent | `sole_first` |
| Shared Rank 1 | Rank 1 with at least one tied opponent | `tied_first` |
| Rank 1 including ties | Unique or shared Rank 1 | Sum of the preceding probabilities |
| Top 10 | Rank <= 10 | `top_10` |
| Top 100 | Rank <= min(100, N) | `top_100` |
| Top 0.03% | Rank <= max(1, ceil(0.0003 * N)) | `top_003_percent` |

`generated_contest.evaluate` also returns Monte Carlo standard errors for the
cumulative bands. `contest_rank.estimate_rank` reports them in each probability
object. These standard errors exclude match-model, opponent-field, ownership,
and historical calibration uncertainty.

The existing Top 5 and Top 1% bands remain. `rank_1` is an alias for the sole
first cutoff in `objective_cutoffs`, not an additional mutually exclusive band.

### Contest-size examples

| Entries | Top 0.03% cutoff | Baseline probability of Rank 1 as a percentage |
|---:|---:|---:|
| 1 lakh / 100,000 | 30 | 0.001% |
| 5 lakh / 500,000 | 150 | 0.0002% |
| 10 lakh / 1,000,000 | 300 | 0.0001% |
| 25 lakh / 2,500,000 | 750 | 0.00004% |
| 50 lakh / 5,000,000 | 1,500 | 0.00002% |
| 1 crore / 10,000,000 | 3,000 | 0.00001% |

The percentage column is the probability of one uniformly selected entry being
Rank 1, not an estimate that an arbitrary lineup will win. Actual top-0.03%
probability depends on the lineup, joint match scores and opponent field.

Exact duplicate XI/C/VC frequency remains separate in generated-field output.
A duplicate entry is not necessarily tied for first; conversely, different
entries can tie on fantasy points.

## Frozen forecast compatibility

- `disha.contest.probability-forecast.v2` requires sole first, tied first, Top 5,
  Top 10, Top 100, Top 0.03% and Top 1% probabilities, plus field-size cutoffs.
- Version 1 forecasts retain their original five probability fields. Their
  `unsupported_bands` lists `top_100` and `top_003_percent`; no zero or invented
  probability is added.
- Post-result evaluation always computes actual outcomes for every band. A
  missing legacy prediction produces null Brier/log-loss metrics for that band.
- `contest_outcome` and `contest_cohort_calibration` retain optional new metrics
  across reconciliation and aggregation. Walk-forward evaluation uses the original
  four cumulative bands for legacy forecasts and the expanded set when available;
  missing new bands are not imputed or reported as zero.
- Both `estimate_rank` and generated fields can be conditional simulations.
  Neither becomes historically calibrated through schema changes, test counts,
  larger simulation counts or a real contest entry count.

## Fifty-scenario evidence registry

`match_scenarios.registry()` exposes stable IDs `01` through `50`, required
inputs and implementation status. `evaluate_match(record, teams=...)` replays
both innings independently with `match_ledger.audit_innings`, then emits
composable labels with batting/bowling sides and observed opportunity
participants. It does not force a symmetric label onto both sides.

- **Executable ledger labels:** 28 batting, bowling and result events supported
  by delivery and scorecard evidence.
- **Evidence-conditional labels:** the other 22 scenarios are executable when
  their declared source-attested inputs are present. These include promotion,
  handedness, star failure, swing/seam, spin matchups, workload/tactical changes,
  dew/pitch/rain, DLS, directional boundaries, Impact Player and keeper catches.
- `evaluate_match(..., scenario_evidence=...)` accepts scenario IDs with exact
  required fields and a source string. Missing fields are returned in
  `unavailable_scenarios`; contradictory or unknown evidence fails validation.
  Missing evidence is not treated as proof that the event did not happen.

The registry and all 50 evaluators being complete does **not** mean the trained
model has learned these effects or that a fixture supplies every evidence input.
Thresholds are research conventions, not independently validated parameters.
Beneficiary IDs identify event participation or opportunity, not future fantasy
upside or causal benefit.

Unknown dismissal types never imply bowler credit. A separately observable
batting opportunity may still be reported. Simulated pitch/weather draws are
assumptions, not observations of heavy dew, dry deterioration or rain. Stumping
replay requires explicit wicketkeeper identity.

### Additional evidence highlights

- DLS uses the supplied revised target, overs and resources to recalculate runs
  and balls remaining. It does not claim an ICC DLS table was fitted.
- Tactical changes compare expected and actual batting/bowling allocations;
  generic outcomes are not promoted to tactical evidence.
- Swing/seam and directional boundaries require delivery-linked tracking evidence.
- Dew and pitch observations trigger review adjustments only; they do not change
  trained probabilities without a validated model.

## Reduced-overs ledger correction

`match_ledger.audit_innings(..., max_overs=...)` accepts the same reduced-overs
limit used by the simulator. `BallByBallGenerativeSimulator` binds this limit to
its replay call. This fixes a shortened-innings audit inconsistency; it does not
add DLS target revision or claim why the match was shortened.

## Not established by this work

- Not every fixture supplies the source evidence required by all 50 conditional
  evaluators. Hidden-variable learning and predictive validation remain separate.
- The scenario layer is a local library, not a new public API or deployed Lambda
  route. Existing lineup optimization behavior is unchanged.
- Actual opponent compositions, duplicate-field calibration, contest outcomes,
  profit, Rank 1 reliability and model predictive certification remain unproved
  without timestamp-valid historical evidence and frozen prospective validation.
