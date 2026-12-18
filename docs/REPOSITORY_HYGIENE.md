# Repository maintenance

## Current structure

The repository contains the public frontend, primary FastAPI/intelligence application, maintained compatibility interfaces, historical inputs, model registry, tests and AWS deployment definitions.

## Boundaries

- Historical Cricsheet inputs and explicitly provisioned databases remain source evidence; they are not demo data.
- Generated simulations, model checkpoints, browser state, credentials and machine-specific logs must remain outside Git.
- Immutable research artifacts and acceptance evidence belong in the configured AWS evidence store with checksums.
- Legacy prototype code, demo applications, retired archives and unrelated submodules are not part of the maintained product.
- Public matchday research does not require login. Private workspaces and administrative research operations remain protected.

## Maintenance checks

Before merging, run the full Python suite, frontend lint/typecheck/build and repository searches for deleted paths and agent-tool-specific configuration. Verify production behavior separately from scientific validation.
