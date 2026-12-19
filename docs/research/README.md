# Research evidence and limitations

Research records describe observed evaluations, not production or contest certification.

- `state.json` records historical model and execution state.
- `experiments.json` and `results.tsv` contain retained experiment records.
- `protocol.md` defines the bounded evaluation protocol.
- `acceptance-matrix.json`, `certification-matrix.json` and `milestones.json` define evidence gates.
- `bbl-qualification.md` and `full-match-evaluation.md` record cohort limitations and evaluation outcomes.

Immutable run artifacts are stored in the configured AWS S3 evidence buckets, with source and artifact checksums. Git does not store generated joint-score matrices, local model checkpoints or machine-specific logs.

No model, lineup or rank probability is promoted solely because code, CI or a retrospective simulation passes. Independent confirmation and actual contest evidence remain separate requirements.
