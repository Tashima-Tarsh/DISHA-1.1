# Repository maintenance audit — 2026-12-21

Baseline: `61564019e53ffc053b84d1e9ad2d6a539dd6c579` (PR #224).

- Reviewed metadata for 222 pull requests numbered #1–#224; #152 and #183 are issues.
- Verified all 219 merged PR commit SHAs are ancestors of the baseline. Closed/unmerged #16, #17 and #165 were not blindly merged; PR #20 addresses the historical identity/opportunity work from #16/#17.
- Scanned 603 tracked Python source files (64,008 lines) structurally; no AST parse errors or bare exception handlers. Identified three duplicate top-level definitions/imports.
- AWS baseline: production alias 63 matched the baseline source revision; 67 invocations, zero Lambda function errors and zero throttles in the sampled 24-hour interval. This does not establish HTTP success for every request.

## Targeted corrections

- Corrected three wrong H2H dot-count accesses and removed the duplicated encounter class.
- Removed duplicate imports, rejected JSON exponent overflow, and stopped printing unrestricted exception details to the runtime log.
- Included required JSON intelligence artifacts in the wheel and added explicit HTTP client dependency and Lambda artifact smoke checks.
- Migrated 20 fitted empirical distribution records from the repository's immutable legacy pickle to plain JSON. Original pickle SHA-256: `6f795bb720e62b61ec7bc154b43a2aeb3a41965dbb491fdb2812f94e77d73a2b`. No new fit or changes to numerical parameters. JSON schema validation rejects duplicates, non-finite values, invalid parameters and executable legacy formats. External legacy artifacts require explicit trusted migration or refitting.
- Deployment uses a version-pinned S3 object when available, revision-guarded Lambda updates/alias changes and a code checksum guard; avoids creating identical IAM policy versions.
- CI tests include the distribution artifact and regression cases.

## Scope

This is a structural audit of current source plus full historical PR reconciliation, not a line-by-line re-review of every historical diff. Do not claim zero remaining debt, full scientific calibration, or a particular contest rank. The previous runtime package was close to Lambda's 250 MiB uncompressed ceiling; maintain headroom and track the size on every build. Long functions remain candidates for incremental refactoring only when backed by tests. Existing research artifacts and data are retained.
