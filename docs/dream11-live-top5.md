# Dream11 / Mega League live Top-5 deployment

## Live request

`POST https://disha1-1.thenitishkr.in/api/model/lineup`

The existing request body may now include:

```json
{
  "num_teams": 5,
  "max_overlap": 8
}
```

All existing `analysis_id`, `pool`, `rules`, `mode`, and `ownership_weight`
requirements remain unchanged. The saved analysis supplies the player means and
quantiles; the screenshot/workstation tool `scripts/dream11_post_toss.py` supplies
an independent screenshot-driven workflow when no trained projections exist.

The response contains `lineups` with `rank` 1–5 and `teams_generated`. The
`players` top-level field mirrors rank 1 for backward compatibility. Each lineup
keeps its exact legal constraints and C/VC assignment proof information.
Subsequent lineups are MILP-optimal under previous-lineup overlap constraints;
they are not independently enumerated over all legal lineups. `rank_one_claim`
is null and no actual Dream11 rank is guaranteed.

Omit both new fields to receive the original single-lineup response unchanged.

## Deployed evidence — 2026-12-20

- GitHub source commit: `f2746e9c47938fcb59b6343d8ee636286805462a`
- Lambda: `disha-cricket-model-runtime-Handler-2WZtavKLnTpb`
- `prod` alias moved from version **58** to **59**
- API Gateway `74iot0ejmj`, stage `app-v1`, deployment `k4730m`
- Artifact SHA256: `a0cf963cea2fdf648c16a8f7debd6d09fc682ae1846cebab665308faf9d9f459`
- Python 3.11 Lambda-runtime smoke: portfolio ranks `[1,2,3,4,5]`, handler import OK
- Direct Lambda invocation: HTTP 200, `ExecutedVersion=59`, five saved lineups
- Public CloudFront `/api/model/lineup`: HTTP 200, five saved lineups
- Public synthetic verification analysis: `c6466ebd5f924c5a83e06499ca41cd6a`
- Public synthetic saved team: `66f46abe36807c47811a49451c1d12ba`
- Private synthetic saved team: `1e351d5fb14f13f8a57f484f39c857d6`

The analysis/team records explicitly say `synthetic deployment verification only`.
They are not a real fixture, confirmed XI, or prediction.

## Packaging environment note

The existing build script assumes a Python 3.11 workstation. This SageMaker host
has Python 3.13, so the script cannot find the pinned NumPy 1.26 wheels.
Version 59 was produced from the previous verified Lambda package, replacing
only the reviewed optimizer, handler and source-revision files. The exact
dependency package was preserved and the new code was exercised with the real
Python 3.11 interpreter in the SageMaker-allowed Docker network.

A subsequent release should use a clean Python 3.11 build runner (or a reviewed
SageMaker Docker wrapper) and `infra/aws/build_runtime.sh`, not reconstruct a
package by patching its predecessor. Do not claim clean-build reproducibility
for version 59.

## Rollback

```bash
aws lambda update-alias \
  --function-name disha-cricket-model-runtime-Handler-2WZtavKLnTpb \
  --name prod --function-version 58
aws apigateway create-deployment --rest-api-id 74iot0ejmj \
  --description 'Rollback Top-5 to Lambda 58'
```

Then update stage `app-v1` to the rollback deployment ID. Do not delete the
version-58 artifact or synthetic verification records without a retention review.

## Remaining boundaries

- This deploys the Lambda research path, not the separate FastAPI/Cognito
  `/api/v1/match` ECS path.
- CloudFront `/api/v1/*` routes are still not part of the deployed Lambda service.
- Live readiness intentionally remains research-only, not production certified.
- GitHub branch CI is configured for feature pushes; PR merge and CI results
  must be checked on GitHub.
