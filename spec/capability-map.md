# Capability Map: Auditable Fantasy Forecast Evidence V1

| Module id | Responsibility | Depends on |
|---|---|---|
| `evidence-contract` | Validate sourced match, XI/C/VC, contest, forecast and result evidence without inventing missing facts. | — |
| `production-workflow` | Validate match-specific rules, participants and candidates; compose conditional joint player forecasts and rank-1-targeted teams with explicit cold-start/omission risk. | `evidence-contract` |
| `forecast-registry` | Preserve immutable pre-lock or caller-attested team forecasts and exact scoring/multiplier inputs. | `production-workflow` |
| `result-reconciliation` | Reconcile authentic completed player points and leaderboards against frozen team records. | `forecast-registry` |

Build order: `evidence-contract` → `production-workflow` → `forecast-registry` → `result-reconciliation`.

V1 excludes player-model retraining, opponent-field calibration, rank-probability promotion, browser automation, payment/entry actions, and production deployment. Existing research_records, contest_outcome and contest_probability modules are reused where their contracts already satisfy the requirement.
