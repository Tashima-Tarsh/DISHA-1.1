# DISHA-1.1

Cricket intelligence, joint match simulation and fantasy-team research.

The public website is **https://disha1-1.thenitishkr.in/**. Matchday research and public saved records do not require a login. Private workspaces and research administration remain protected.

## What the product does

- Resolves fixtures and canonical player identities from recorded evidence.
- Simulates joint player performances with format-specific models.
- Applies supplied contest credits, roles and captain/vice-captain constraints.
- Saves and retrieves research analyses and teams.
- Records model provenance, validation results and explicit evidence limitations.

It does **not** guarantee Rank 1, certify official fantasy outcomes or treat caller-supplied listings as independently verified observations.

## Repository map

| Path | Purpose |
| --- | --- |
| `frontend/` | Public React and TypeScript application |
| `gl_engine/` | FastAPI application, simulation, intelligence and evidence services |
| `training/` | Model training and evidence ingestion |
| `edgeforge/` | Maintained compatibility interfaces |
| `internal/` | Runtime entrypoints, build metadata, engineering instructions and configuration |
| `infra/aws/` | Lambda, API Gateway, CloudFront and build definitions |
| `scripts/` | Existing training, evaluation and matchday execution tools |
| `data/` | Historical source records and provisioned research inputs |
| `model_registry.json` | Versioned model artifact bindings |
| `tests/`, `intelligence_tests/` | Maintained regression and integration tests |
| `docs/` | Current architecture, operations and research documentation |

Generated simulations, local credentials, browser sessions and machine-specific worktrees are not repository content. Immutable research evidence belongs in the configured AWS evidence store.

## Local development

Python 3.11 or 3.12 and the current Node LTS are recommended.

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
```

Frontend:

```bash
npm --prefix frontend ci
npm --prefix frontend run lint
npm --prefix frontend run build
```

The existing AWS CodeBuild projects package and deploy the production application. Do not use stale archives, demo fixtures or generated outputs as production inputs.

## Research integrity

Chronological model fitting, source checksums, cohort identity resolution and independent evaluation are required before any model promotion. Historical scorecards and synthetic test inputs are not official contest observations.

See [documentation index](docs/README.md), [scientific validation](docs/MODEL_VALIDATION.md) and [research evidence and limitations](docs/research/README.md).
