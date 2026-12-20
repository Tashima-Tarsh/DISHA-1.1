# Upstream source integration — 2026-12-20

This release preserves upstream sources in their original form and binds them to
exact revisions, licenses and S3 content hashes. The three operator-excluded
datasets are out of scope: actual ownership contest records, measured pitch
characteristics, and detailed fielding opportunities.

## Preserved upstreams

| Upstream | GitHub handling | S3 handling |
|---|---|---|
| cricketdata | Pinned independent GPL-3 submodule, not linked into MIT runtime | Original compressed source, hash-verified |
| Open-Meteo open-data | Pinned CC-BY-4.0 source submodule | Original compressed source, hash-verified |
| T20-MDP-optimisation | Exact revision reference only; reuse license undeclared | Reference only |
| cricket-mcp | Exact revision reference only; reuse license undeclared | Reference only |
| Cricsheet Register | Four content-addressed snapshot references | Original CSVs, hash-verified |

See [machine-readable source catalog](../internal/config/upstream_sources_20261220.json)
for all immutable keys, exact upstream commits, document/reference links,
licenses, attribution, and archived row counts. All six archive objects were
downloaded from their original sources, checked and read back from
`s3://disha11-cricket-data-prod/gl_research/upstream/20261220/`.
The identical catalog was read back from `s3://disha11-cricket-data-prod/gl_research/upstream/20261220/catalog/24be11c551250e2d25754baaa7e307e0339af1a2369b2891f6716e26469d4312.json` (SHA-256 `24be11c551250e2d25754baaa7e307e0339af1a2369b2891f6716e26469d4312`).
Source snapshots are separate from model inputs and archived training data.
Cricsheet data is attributed to Cricsheet under ODC-By 1.0.
Open-Meteo data and documentation retain upstream attribution.

## Verification

```bash
python -m gl_engine.intelligence.upstream_sources
python -m gl_engine.intelligence.upstream_sources --verify-s3
```

GitHub submodule pointers pin the originals; the app does not import or execute
the archived code. Original papers, public Dream11 historical reconstructions,
and rule documents are linked rather than copied or scraped without verified
permission. Dream11's public scorecard reconstructions are not actual contest
scores or a new independent evaluation set. Source archive integrity is not
analytical integration, model training, or promotion. Existing models, validation
artifacts, scoring versions, datasets, and the no-fixed-quota policy are preserved.

## Native opt-in integration

- `OpenMeteoAdapter.historical_weather` exposes the ERA5 reanalysis endpoint for retrospective context only; it does not train or apply weather coefficients or infer pitch dew.
- `multivariate_proper_scores` exposes bounded empirical energy and variogram scoring for aligned joint forecasts. It is an independent native implementation of published methods, not copied upstream source and not a calibrated claim.
