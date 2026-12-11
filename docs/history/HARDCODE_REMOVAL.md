# Hardcoded fixture data removal

Removes shipped fixture-specific outputs and default identities from legacy runtime paths. Real Cricsheet historical archives, DuckDB evidence inputs, trained model artifacts and scoring rules remain. The old fixture is retained solely in tests/fixtures to exercise existing regression tests; it is excluded from the runtime Docker image. No old fixture is available as a runtime default.

Fixed registry, historical split estimates, static matchup and scenario outputs are retired (HTTP 410). Missing pitch metadata is not invented. The legacy CLI requires explicitly supplied fixture JSON. Removed generated state, fixed exports, caches and historical report copies from the current tree; no Git history rewrite.

The authenticated AWS workspace has a separate deployment path. This change requires CI and release verification; it is not certification of all model assumptions or live-data feeds.

Additional frontend defaults removed: preselected IPL team list, fixed captain credits/team/projected points, missing roster confirmation and numeric player evidence substitutions. Legacy scenario heuristics and model assumptions still require separate validation; these are not observed facts.
