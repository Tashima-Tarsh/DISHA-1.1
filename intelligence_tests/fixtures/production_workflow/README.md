# Synthetic production-workflow CLI fixtures

These deterministic, checked-in inputs exercise `scripts/evaluate_production_workflow.py` on any clean CI runner. They contain only fictional `Synthetic Player NN` records and seeded random test samples; they are **not cricket observations, model outputs, player forecasts or contest evidence**.

- `players.json`: 24 source records, with 14 eligible identities across two hypothetical sides and 22 scenario participants.
- `report.json`: a synthetic ledger-shaped research report with 48 scenarios and 96 audited-innings labels used solely for schema validation.
- `samples.json`: seeded Normal(35, 10) test matrix, shape 48×22, from NumPy RNG seed 20261222. It is converted to an aligned `.npy` temporary file by the test.

The CLI test asserts the valid 83.5-credit XI, omissions, hashes, reproducibility and overwrite rejection. These values are contract fixtures, not cricket forecasts or calibration claims.
