# DISHA shared operations boundary

## Decision
One operator interface, two isolated projects. GitHub is the code source of truth;
AWS is the workload/evidence source of truth. The cricket warehouse, trained
models, simulation workers, scoring and run results belong to DISHA-1.1.
DISHA8.2 owns its payment services, payment secrets, databases and deployments.
Never expose payment credentials or payment/customer records to cricket tools.

Use IAM Identity Center or an approved short-lived credential provider with
separate project and environment roles. No shared long-lived access keys or
account-wide admin token in ChatGPT, Kilo, source control or a public endpoint.
A work token does not by itself grant AWS access. Configure an approved
connection to the actual workload account; account IDs and bucket names are
operator configuration, not public source code. Keep the organization management
account out of application execution. Do not circumvent organization SCPs.

## Existing components to retain
- Cricket historical research: gl_engine/aws_research_mcp.py, the IAM-authenticated
  API and the existing Athena warehouse. Do not use the legacy MCP fallback for
  production evidence.
- Cricket inference: existing delivery models, joint statistics and GL optimizer.
  Do not train anew per fixture; reuse the verified checkpoint and immutable
  warehouse snapshot. Post-toss inference only.
- Payments: separate DISHA8.2 repository, its production CI, release scripts
  and ops/verify-production.sh. No payment changes in a cricket pull request.
- Both agents use isolated branches/worktrees and reviewable PRs. CI precedes
  merge/deployment. AWS runtime code/image digest must match the approved commit.
  Local modifications must never be the sole copy of production code.

## Evidence gate (implemented in this branch)
Set DISHA_AWS_REGION, DISHA_GL_BUCKET, DISHA_GL_BUCKET_OWNER and
DISHA_EXPECTED_AWS_ACCOUNT in the authorized local/service environment.
Use the standard AWS credential chain (a named SSO profile may be selected).

    python -m gl_engine.gl_evidence_gate MATCH_ID RUN_ID --profile disha-cricket

The existing AWS cricket MCP now exposes cricket_gl_run_readiness with match_id
and run_id. It is stdio, not a publicly hosted ChatGPT connector. A secured remote
MCP transport or approved connector still needs separate deployment/registration.
The CLI and MCP use the same verification function; no second scoring engine.

The producer must publish under
gl_research/runs/MATCH_ID/RUN_ID/ with S3 versioning enabled. Publish the manifest
last, after durable objects exist. Never overwrite a completed run identifier.
Legacy files, pre-toss summaries and screenshots do not satisfy this gate.
Required manifest:
- schema_version=1, project=DISHA-1.1, match_id, run_id, status=COMPLETED
- confirmed_participants=true, designated_roles_verified=true, player_ids
  (22-24 distinct canonical IDs as applicable to format)
- toss.batting_first, scoring_version, model_version, source_sha256 (SHA-256),
  input_cutoff and completed_at (timezone-aware timestamps)
- simulation_count and contest_capacity (positive integer counts)
- artifacts.joint_scores, artifacts.lineup_inputs and artifacts.evaluation;
  each has filename, size in bytes, sha256 and S3 version_id.

The gate checks caller account, run identity, completion, required metadata,
version-pinned object access, size and full byte digest. It reports a precise
blocking stage rather than fabricating results or falling back to web guesses.
EVIDENCE_READY_FOR_REVIEW means integrity/provenance checks passed, NOT that
the matrix content or statistical predictions were certified. Synthetic field
ranks must remain explicitly labeled. A later evaluation stage must verify matrix
dimensions, identities, scoring, independent samples and statistical calibration.
Actual contest rank needs actual field data; never promise a winning rank.

For an existing local historical run, independently inspect manifest artifact
hashes, the finite aligned joint matrix and recorded convergence without changing
the run or claiming AWS access:

    python -m gl_engine.intelligence.research_run_inspector gl_research/runs/MATCH_ID/RUN_ID/

`LOCAL_RESEARCH_INTEGRITY_VERIFIED_NOT_CERTIFIED` verifies local artifacts only.
It does not replace the AWS gate, confirmed participants/toss, verified roles,
complete scoring, matched incumbent evaluation, or independent predictive review.

## Next deployment gates (not performed by this branch)
1. Approve the correct account connection and record actual inventory of ECS,
   EC2, S3, Athena, Glue, model artifacts, logs, worker execution and costs.
2. Provision least-privilege project-specific identity roles. Use the optional
   reader role template only after checking existing bucket policy, permissions
   boundaries, SCP and KMS key policy. Do not replace an existing bucket policy.
   The source identity also needs permission to assume this role. A direct
   workload-account connector is preferable when role chaining is unsupported.
3. Modify the actual simulation producer to publish this contract and periodic
   progress (run ID, PID/task, completed/total simulations, stage, heartbeat,
   elapsed time, failures). Existing outputs remain preserved. Confirm S3
   versioning, encryption, retention and budget before changes.
4. Run CI and UAT with a real fixture. Test wrong-account, missing artifact,
   stale run, invalid scoring version and corrupted matrix; block final output
   on failures. Reconcile producer commit, model and data hashes.
5. Deploy one cricket inference job interface with idempotent run IDs and
   bounded time/cost; expose only named operations via authenticated API/MCP.
   Keep training and inference queues separate and reuse warm/cached inputs.
   Log progress in structured CloudWatch logs; avoid repeated full S3 scans.
6. Acceptance: Kilo and ChatGPT can read the same real run ID and digest,
   retrieve failure reasons, and independently evaluate the same joint matrix.
   Read-only tool access first; job submission/deploy roles separately approved.
   Payment reconciliation must still pass; no shared payment/cricket secrets.

Do not delete, resize or migrate existing instances or buckets based on the
identity-account inventory alone. Roll back code via PR revert; do not delete
immutable data. AWS production changes require the correct account, approved
scope and verified CI.
