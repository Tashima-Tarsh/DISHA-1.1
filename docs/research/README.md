# Research evidence and limitations

Research records describe observed evaluations, not production or contest certification.

- `state.json` records historical model and execution state.
- `experiments.json` and `results.tsv` contain retained experiment records.
- `protocol.md` defines the bounded evaluation protocol.
- `acceptance-matrix.json`, `certification-matrix.json` and `milestones.json` define evidence gates.
- `bbl-qualification.md` and `full-match-evaluation.md` record cohort limitations and evaluation outcomes.

Immutable run artifacts are stored in the configured AWS S3 evidence buckets, with source and artifact checksums. Git does not store generated joint-score matrices, local model checkpoints or machine-specific logs.

Operator policy: **scientific certification is not a prerequisite for engineering release, matchday simulation or legal Grand League lineup generation.** Rank 1, with top five as the secondary target, is the modeled optimization objective. Existing metrics and independent observations remain diagnostic evidence; no unmeasured rank outcome is guaranteed. Historical performance and model changes retain their actual evidence and rollback provenance.

**Two-stage matchday:** Before toss, prepare historical context, candidate squad and provisional simulations without a confirmed XI. When toss and confirmed participants become available, validate roles and credits and recompute the final lineup; do not report a provisional roster as confirmed.
