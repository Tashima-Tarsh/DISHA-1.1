# AWS backend handoff — 2026-12-06

Historical API: https://4n8k6xdumc.execute-api.ap-southeast-2.amazonaws.com/v1
Model research API: https://74iot0ejmj.execute-api.ap-southeast-2.amazonaws.com/v1
Both existing /v1 routes require AWS IAM authorization.

Browser-oriented authenticated routes:
- Historical: https://4n8k6xdumc.execute-api.ap-southeast-2.amazonaws.com/app-v1/app
- Model: https://74iot0ejmj.execute-api.ap-southeast-2.amazonaws.com/app-v1/app
- Region: ap-southeast-2
- Cognito pool: ap-southeast-2_xVqiNPAlz
- Public app client: 5viqb9tke35ehpfcou0sefru13
- Admin-provisioned users only; SRP and refresh-token flows; Cognito ID token for API Gateway authorizer. No client secret, AWS access key or provider credential belongs in browser code.
- Browser origin/CORS and real user enrollment/token acceptance remain to be configured and tested when the domain is supplied.

Daily refresh: 02:00 IST; immutable candidate catalog and exact SQL count reconciliation.
Weekly candidate training: Sunday 03:30 IST; only changed validated snapshots; skips already-trained snapshots. The active API remains pinned until candidate feature rebuild, model evaluation and explicit promotion are complete.
Verified daily execution: 96ff19e7-b9c1-4127-aec8-cd6f7555b7d6. Candidate database: disha_cricket_10359339291d8d627b73e697. Matches 23541; appearances 519347; deliveries 11845142; wickets 363301.
Weekly scheduler manual invocation correctly skipped current digest.

Both active conditional nine-event delivery models trained. Cold-start evaluation measures empirical phase-prior log loss on restricted held-out events only; it does not authorize unknown-player inference in the active runtime. Complete fantasy points, distribution calibration and actual contest outcomes require platform rule/role/participation evidence and contest records.
Provider adapters must receive distinct provider fixture IDs and licensed credentials; raw responses do not establish verified fixture identity, toss or XI. No production live-certification claim.

Production release gates: live provider authentication and independent cross-source reconciliation; historical exact scoring and actual contest backtest; calibrated complete outcome simulation; candidate feature/model promotion; browser origin and enrolled-user end-to-end authorization; load and acceptance testing. No domain or frontend changes.
