# DISHA-1.1 deployment and verification

The repository contains the AWS research runtime, its infrastructure templates and a separate local development service. Do not interpret local fixtures, legacy score projections, or an edge health response as production verification.

## AWS runtime
- Build the exact reviewed Git commit with `infra/aws/build_runtime.sh` and its pinned runtime requirements. CodeBuild uploads the ZIP and provenance under `runtime/v1/<commit>/` in the evidence bucket.
- Use `infra/aws/deploy_runtime.py` to verify the artifact digest, publish a Lambda version and update the intended alias. Verify the API Gateway integration and health/readiness separately.
- Infrastructure is declared in `infra/aws/model-research-runtime.json` and `infra/aws/production-edge.json`; review changes to these templates before applying them.
- Record source revision, artifact digest, Lambda version, alias, and smoke test results. Previous published versions are rollback targets.

## Acceptance
A successful build or deployment is not scientific qualification. Use saved joint match scenarios, independently validated scoring and observed contest field/outcome evidence for rank calibration. Never substitute demo data or guessed ownership values.
