# BBL scientific qualification — 2026-12-16

## Status: INSUFFICIENT_EVIDENCE; no promotion

**Policy update (2026-12-20):** The former fixed 80-match protocol is superseded. Historical evidence and findings below remain unchanged as historical records. No fixed match count blocks engineering releases or evaluation in any format. Model promotion still needs scope-appropriate independent evidence and uncertainty; this record does not establish predictive qualification.

This record reports executed AWS research, not a certification claim. Existing
models, datasets and immutable evidence were preserved. No frontend or unrelated
backend changes were made.

## Reproduction on AWS EC2

Execution host: existing `i-010459039afd62e45`, region `ap-southeast-2`.
Inputs: existing BBL archive, incumbent model SHA-256
`7c51d90d2c75759862dfc210d7a6e071aeb90df81c2575596574af1efc55e253`, and
frozen paired/full-match evidence. No new candidate was promoted.

| BBL development result | Reproduced value | Interpretation |
|---|---:|---|
| Incumbent log loss | 1.6517478544212887 | Exact match to frozen experiment |
| Statistical baseline log loss | 1.6467048338819532 | Exact match to frozen experiment |
| Regularized C=0.01 log loss | 1.6244143483091762 | Exact match to frozen experiment |
| Regularized C=0.01 Brier | 0.7444194740113165 | Exact match to frozen experiment |
| Development matches / deliveries | 122 / 27,281 | Not independent confirmation |
| Candidate versus baseline Δlog loss CI95 | [-0.0260690707, -0.0183808351] | Development uncertainty, not future certification |
| Candidate versus incumbent Δlog loss CI95 | [-0.0308963911, -0.0239487920] | Development uncertainty, not future certification |

Preserved result:
`s3://disha11-cricket-data-prod/experiments/20261216/bbl-reproduction-v1/regularization-results.json`.

The 42-match record is **not untouched confirmation**. Independent review
`ses_d7f33f20cffeFP5n8iC96O4sOb` established that it is a post-selection refit
on the original training plus selection rows, evaluated on a 42-match subset of
the original 122-match development test. Its temperature is 1.012324231896113,
not the development candidate's 1.0291256557519517. It therefore validates only
that separately fitted artifact's scoring path, not independent confirmation of
the selected method.

The reproduction exactly recovers its 9,340-delivery log loss 1.6392612925615504
and Brier 0.7491630991594754, and preserves its original baseline/CI. This is not
new uncertainty estimation and does not satisfy the match-winner paired Brier
gate. A fresh, appropriately scoped confirmation cohort of at least 80 eligible
matches is required; **none of these 42 matches may be counted toward it**.

## Winner reproduction and chronology

The reproduction script completed with `selected=raw`, `winner_go=false`, zero
eligible development matches and zero eligible confirmation matches. All 108
post-2024 candidate matches were excluded because their scorecard creation
metadata was on/after the match date. The separate availability diagnostic found
all 662 archived scorecards created on/after match day under this strict
creation-time rule. This is not a successful pre-match qualification result.

Retrospective source-XI/toss replay and pre-match certification are different
protocols. Later scorecard publication does not make a historical replay a valid
pre-match experiment, but it also does not justify weakening the cutoff. The
winner gate therefore remains **INSUFFICIENT_EVIDENCE**.

Evidence:
- `.../winner-report.json`
- `.../availability.json`
- `scripts/scorecard_availability.py`

## Existing immutable full-match result (read, not overwritten)

- 50 matches, 1,100 player-match records, 25 trajectories per match.
- Reconstructed fantasy MAE 38.0360; RMSE 49.9482; P10–P90 coverage 66.45%.
- Wicket MAE 2.6732; RMSE 3.3251 over 2,500 simulated innings.
- 30 explicit exclusions; official roles, credits, run-out directness and HERO11
  points are not independently available.
- Report SHA-256: `5f920c31bc32a0442a4f875e914a87fb08e66b406a321c422f8ce673a243523b`.
- Status: `RECONSTRUCTED_RESEARCH_NOT_OFFICIAL_FANTASY_QUALIFIED`.

The full-match artifact demonstrates execution and exposes poor interval coverage
and substantial player-point errors. It is not proof of fantasy calibration.
There is no official contest-field evidence and no ranking/ROI qualification.

Evidence: `.../full-match-report.json`.

## Conditional model diagnosis

The frozen paired development result improves team-total MAE from 29.1195 to
24.4173 and RMSE from 37.0085 to 31.9387, with a paired MSE difference CI95 of
[-650.0462, -62.6788]. However winner log loss worsens from 0.7827 to 0.7994 and
winner Brier worsens from 0.5390 to 0.5548. Better totals therefore do not imply
better match-outcome probabilities. The conditional candidate remains rejected
for scientific qualification, not silently promoted.

Remaining model errors to investigate without touching final confirmation:
phase-specific run rates, chase behavior, cold-start players, bowling workloads,
wicket allocation and joint outcomes. No new candidate is claimed to fix these
from the reproduced aggregate alone.

## AWS/MLflow execution evidence

- Existing S3 MLflow database initially had 26 finished runs and no BBL runs.
- Reproduction is now recorded as MLflow experiment **4**, run
  `6085e3da9f784e2692791db3336a25e0`, status **FINISHED**, with exact metrics,
  source archive/model checksums, evidence links and `INSUFFICIENT_EVIDENCE`.
- Versioned MLflow database:
  `s3://disha11-cricket-data-prod/mlflow/versions/bbl-reproduction-20261216-v1/mlflow.db`.
- No registered model or production promotion was created. Independent subagent
  scientific review was unavailable due to tool rate limiting; no approval claimed.
- The BBL reproduction artifacts are preserved in S3 under
  `experiments/20261216/bbl-reproduction-v1/`.
- Actual training Lambda is `disha-cricket-model-training`, Python 3.12.
- It initializes NumPy/joblib successfully. A `/dev/shm` joblib warning selects
  serial operation; no missing-NumPy crash was observed.
- The existing invocation completed after 739,584 ms and used 3,001/3,008 MB.
  No model artifact was produced. This is a memory-bound training execution
  failure, not a NumPy import crash.
- A bounded `dependency-check` action was added and executed successfully in
  Lambda version 3: Python 3.12.16, NumPy 2.4.6, SciPy 1.17.1, scikit-learn
  1.8.0 and joblib 1.6.0; model loading is available. No corpus was downloaded
  and no model was trained during this check.
- Package: `s3://disha-cricket-evidence-foundation-archive-wcey2ak5ftu1/runtime/training-handler/dependency-check-v1/function.zip`.
- Dependency verification is complete. Full Lambda training remains unverified
  and must use bounded/chunked execution or the existing CodeBuild path.

## Scientific controller

`gl_engine/intelligence/scientific_status.py` now enforces:
- untouched confirmation and minimum 80 eligible matches;
- log-loss and Brier improvement with paired CI95 entirely below zero;
- separate full-match and fantasy acceptance;
- explicit approval before scientific qualification/promotion;
- deployed revision only after approval.

The status cannot become `PRODUCTION_PROMOTED` from training, CI or deployment
alone. Regression tests cover the minimum sample, untouched holdout, paired
metric and approval requirements.

## Independent scientific review — 2026-12-16

Verifier `ses_d7f33f20cffeFP5n8iC96O4sOb` independently rejected qualification.
Its critical finding is that the 42 matches are not untouched: they are a subset
of the original 122-match development test after a post-selection refit. The
frozen scoring reproduction is valid for that separately fitted artifact, but
its baseline/CI is passthrough reproduction, not a new independent comparison.
No paired Brier winner-gate evidence exists.

The review also requires:
- provenance-bound match IDs and availability checks, not bare untouched booleans;
- a same-match incumbent/baseline comparison with paired log-loss and Brier CIs;
- full-match matched baselines, uncertainty and convergence on untouched matches;
- enforced promotion gates integrated with evidence and approval, not helper-only
  status labels;
- independently inspected training artifacts before claiming execution success.

`winner_gate` now requires a `disha.scientific-partition.v1` manifest with
nonempty disjoint training/calibration/selection/confirmation IDs, no selection
overlap, no prior confirmation opening, verified availability and a count match.
The 80-match threshold is fixed and no longer overridable by callers.

The eligibility inventory now reports `confirmation_used_for_selection=null`
and `confirmation_overlap_checked=false` until actual provenance evidence is
provided. No claim that 42+38 creates an untouched 80-match confirmation remains.

## Bounded training execution — completed, not qualified

A new bounded EC2 training run completed at code revision
`52d9ccacfc8acbb0cc50fc4d5c224852e6bac2f5`, using checksummed archive
`10359339291d8d627b73e69799a85f15b5ddb49d0629ca0b29c7deb139230ec0`.
The model loaded successfully with 1,593,193 train, 245,196 calibration and
516,145 test deliveries. Test log loss is 1.6094369712334384 and multiclass
Brier 0.7398152346474532. It converged in 851 iterations and remains
`DELIVERY_MODEL_EVALUATED_NOT_CERTIFIED`.

- Model SHA-256: `623b1ab5aa256164fc989a0ce1f139d25e1b403559acf1208f15105198e63352`
- Evidence SHA-256: `359d5fc57fe2354792185b5b2f05358a573d9b2b3b9181c27974c35ff66c583e`
- Artifacts: `s3://disha-cricket-evidence-foundation-archive-wcey2ak5ftu1/research/training/52d9ccacfc8acbb0cc50fc4d5c224852e6bac2f5/male/`
- MLflow experiment 4, run `5123de1833694e33914c78d8ee2b5da0`.
- Versioned database: `s3://disha11-cricket-data-prod/mlflow/versions/bounded-training-52d9ccac-20261216-v1/mlflow.db`.

The earlier CodeBuild run failed at the evidence upload because its role may
write only a previously pinned model prefix. No IAM policy was changed. The
successful EC2 artifact is under an authorized research prefix and does not
replace the incumbent or establish BBL/fantasy qualification.

## Historical research blockers (as recorded 2026-12-16; fixed quota superseded)

1. At least 80 genuinely untouched eligible BBL matches, disjoint from every
   training, calibration, selection, diagnostic and prior evaluation match;
   then the predeclared paired log-loss and Brier winner gate.
2. Official fantasy roles, credits, scoring and independently verified historical
   points for fantasy qualification.
3. Full-match team totals, wickets, extras, chase behavior and joint distribution
   calibration on a separate untouched evaluation.
4. BBL MLflow experiment/run records for new experiments, with artifact links.
5. Completion and independent verification of the existing training Lambda run.
6. Other competitions remain **NOT_EXECUTED** for scientific qualification.
   Data integration is not model qualification. BBL protocol corrections and
   fresh confirmation evidence are prerequisites before independent IPL, ILT20,
   SA20, PSL, CPL, BPL, LPL, international or Hundred evaluation.
7. Interactive Cognito browser acceptance is not verified. The actual pool,
   client and confirmed user exist, but no browser automation or authorized
   interactive credentials are available in this environment. Unauthenticated
   API access correctly returns 401. No login success is fabricated.
8. Independent scientific review is complete and rejects qualification. No
   reviewer approval for promotion exists.

No production promotion is made.
