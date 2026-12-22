# AWS deployment notes

`strike-os-infrastructure.yml` is an **incomplete ECS/Fargate prototype**, not the source of truth for the verified live DISHA research service. It does not include a service, load balancer, networking, or the live Lambda/API Gateway deployment. Do not deploy it as a production update.

The live research service currently uses separate CloudFormation stacks for evidence, runtime, historical queries, frontend/auth, and the CloudFront edge. `deploy_runtime.py` is the existing artifact-integrity deployment helper, but the live function did not have a `prod` alias during the 2026-12-20 audit. A release must use an explicitly reviewed, source-pinned, checksum-verified deployment with a tested rollback and canary plan.

The prototype now uses the live table names (`cricket-match-states` and `cricket-saved-teams`), enables point-in-time recovery, and retains tables on deletion/replacement. It passed `aws cloudformation validate-template` on 2026-12-20; validation does not make it complete or deployable.

Scientific certification is not a Grand League execution or engineering release gate. The historical readiness endpoint at the audit date reported:

- `RESEARCH_SERVICE_READY_NOT_PRODUCTION_CERTIFIED`
- `qualified_production_model=false`
- `live_xi_verified=false`
- `full_fantasy_calibrated=false`
- `post_match_learning=NOT_CERTIFIED`

New releases report `GRAND_LEAGUE_ENGINE_READY` when required service artifacts are available, the top-five objective, and `scientific_certification_required=false`. Historical calibration assertions must retain their measured evidence; legal matchday input validation still applies.
