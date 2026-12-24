# Asynchronous matchday workers

## Status

The HTTP Lambda submits and reads private jobs; the separate
`disha-cricket-simulation-worker` Lambda executes SQS messages. Deployment and
live recovery evidence are reported in the release ledger. Completion of a
simulation is not predictive validation, contest-rank calibration, model
promotion, or a claim of guaranteed Rank 1.

## Request and ownership

`POST simulation/jobs` requires a private authenticated owner, a complete
caller-attested T20/ODI fixture and roles, 24–300,000 simulations, an unsigned
32-bit seed, the exact deployed 40-character code revision, and an exact
`model.prefix` and `model.manifest_sha256`. The server supplies its evaluated
inventory key and accepted source archive checksum. It verifies that binding
against the existing model inventory. Neither generic teams nor a synthetic
delivery distribution is accepted.

Job IDs derive from the canonical bounded request. Configuration is immutable
under `private-research/v1/<owner>/simulation-jobs/<job-id>/`. Queue envelopes
contain only owner/job identity and digest. `GET simulation/jobs?id=<job-id>`
uses the authenticated caller's owner namespace; another owner receives
`NOT_FOUND`. Workers resolve the immutable configuration, accepted archive,
inventory binding, manifest bytes, and model/evidence integrity again.
`archive_sha256` inside a model/evidence document identifies its training
archive; it is **not** a SHA-256 of the stored JSON file. Each worker release
publishes `simulation-model-integrity.json` with exact S3 object versions,
sizes and byte SHA-256 values for all four evaluated cohorts. The worker
validates both that release-bound object integrity and the internal training
provenance before staging. The release does not change model selection.

## Execution and recovery

`run_batches` remains the only matchday batch runner. It saves complete,
checksummed, ledger-audited batch checkpoints. The worker uploads them as
immutable S3 objects and restores only matching request/model/code artifacts.
Tampered or mismatched checkpoints fail closed.

A request has a per-attempt deadline and cumulative runtime cap. The deployed
worker additionally uses its remaining Lambda time, reserving time for
checkpoint persistence. A limit raises `JobLimitReached`; Lambda does not
acknowledge the message, so the SQS mapping retries it. Eight failed delivery
attempts trigger the DLQ. Blocked or partial jobs are never reported complete.

The final samples and report are immutable and are published before the
completion manifest. A completed duplicate checks all three artifact identities
before returning the manifest. `predictive_validation` and
`automatic_model_promotion` remain false.

## Bounded deployment

- FIFO queue with content-based deduplication and per-job message groups.
- Reserved worker concurrency: **1**; SQS batch size: **1**.
- Worker timeout: **900 seconds**; visibility timeout: **960 seconds**.
- DLQ after **8** receives; queue retention is four days.
- The worker uses the existing read-only model role plus queue-scoped access.
- Release uses the exact CI-built runtime artifact and a `prod` alias.
- Worker readiness is checked before enabling the SQS event-source mapping.
- Failed release disables the mapping and restores the previous worker alias.

The release policy is attached to the existing main-only GitHub OIDC release
role. No model training, deployment of a candidate model, or automatic
production model promotion occurs in this path.

## Acceptance not established by this implementation

Monetary budget enforcement requires deployed AWS Budgets/cost controls and
measured workload evidence; the result manifest marks it unimplemented until
then. There is no 10M-entry performance claim, actual opponent-field calibration,
confirmed XI/toss inference, HERO11 instance scorecard/contest-result ground truth,
or automatic post-match model learning. HERO11 is bound to the reviewed Dream11
scorer for the user-configured instance; that does not supply actual points,
roles, credits, ownership or completed leaderboards.
