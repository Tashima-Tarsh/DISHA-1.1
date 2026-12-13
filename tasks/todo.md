# Evidence-Limited Execution Ledger

Base revision: `777fff4bc6ae000959ab3e84f082f33462803b3f`; branch: `implementation/production-readiness-20261213`. Evidence checked 2026-12-13. Existing staged edits are preserved; the verified slice is proposed for local commit, with no push or deployment.

## Verified implementation slice

- [x] Verify STS identity: `arn:aws:sts::602322433189:assumed-role/disha11-studio-execution/SageMaker`; SageMaker domain `d-qbcocypwpq8y` is InService in ap-southeast-2.
- [x] Read public GitHub repository/default branch and remote HEAD. Authenticated write access is BLOCKED: `gh` unavailable and no credential helper is configured. Do not infer write authorization from public read access.
- [x] Repair confirmed B-bats-first scenario selection in `gl_tail_runner.py`; fail closed when the required scenario is absent.
- [x] Validate saved lineup roles and per-side limits from confirmed stored players; retain distinct leadership, credit and confirmed-XI checks.
- [x] Connect registered frontend lineup generation to save and exact read-back, including negative cases; no credentials persisted.
- [x] PASS local execution: `.venv/bin/python -m pytest -q` => 630 passed, 1 skipped. Command `python -m pytest -q intelligence_tests/test_aws_research_mcp.py` => 4 passed in trusted environment; full-suite focused AWS test also passes in `.venv`.
- [x] PASS frontend: `node --test scripts/test-match-intake.mjs` => 4 passed; `npm run build` succeeds; `npm run lint` completes with five pre-existing warnings in PlayerIntake, CloudWorkspace and StadiumWebGL.
- [x] Independent reviewer findings addressed: full lineup comparison, discriminating explicit-B scenario test, forged labels, wrong credits, duplicate leaders and per-side negative coverage. Reviewer had no shell permission and did not independently execute tests.

## Existing research evidence recovered

- [x] Existing experiment results and model registry retained. Recorded frozen-holdout model evaluations are not full-match/fantasy certification and no production promotion is authorized.
- [x] Pitch Nama located: `https://github.com/himmatsgrewal/pitchnama`, revision `d416cc157602049eee51a51a13d3aae66e5ad155`, MIT code license. Upstream describes matchup analytics and marks tilt calibration/venues as pending. Existing local tilt heuristic is not a validated pitch or weather engine.
- [ ] Obtain/checksum upstream Pitch Nama source and run bounded matchup-baseline evaluation before integration; do not import its unverified formulas as environmental observations.
- [ ] Execute one immutable `gl_research/runs/<match>/<run>/` historical certification with genuine 300,000 joint ball-by-ball trajectories, confirmed XI/toss, checksummed inputs, manifest-last publication and independent evaluation. No such run currently exists; `gl_research/runs/` is empty. Simulation limit edits are not execution evidence.

## BLOCKED mandatory gates

- [ ] Production login/browser journey, deployed revision and API behavior: BLOCKED pending production approval and credentials via approved authentication. CloudFront inventory denied `cloudfront:ListDistributions` on `*` for the assumed execution role.
- [ ] Training EC2 verification/benchmark: BLOCKED `ec2:DescribeInstances` for `arn:aws:ec2:ap-southeast-2:602322433189:instance/i-010459039afd62e45` by the assumed execution role. SSM execution exists only as earlier recorded state, not reproduced in this pass.
- [ ] DynamoDB inventory: BLOCKED `dynamodb:ListTables` on `arn:aws:dynamodb:ap-southeast-2:602322433189:table/*`; table-specific read/write access remains unverified.
- [ ] GitHub commit, PR, merge and production deployment: explicit mutation/publication approval required. Do not mix `.kilo/kilo.jsonc` credentials/MCP configuration into the code commit.
- [ ] Warehouse completeness, model promotion, 300,000-run convergence, actual runtime/peak memory and full production certification: NOT EXECUTED; no PASS claimed.
- [ ] Daily operating instructions and completion certificate: BLOCKED until a verified production journey exists.
