# STRIKE//OS research intelligence runtime

Use the direct local commands documented in [README](../README.md). The backend and CLI share the same implementation. No AWS or remote training endpoint is required.

- Model catalog: `python -m gl_engine.intelligence catalog`, or GET `/api/intelligence/models`.
- Real historical training: `python -m gl_engine.intelligence train --source <archive> --gender male|female`.
- Fixture analysis: `python -m gl_engine.intelligence analyze --fixture <confirmed-json>`.
- Model status and saved reports: GET `/api/intelligence/status` and GET `/api/intelligence/report/{match_id}`.
- Authenticated match analysis: POST `/api/intelligence/analyze`. The React intelligence workspace uses this same endpoint.
- All 36 reference kernel IDs remain executable locally through `gl_engine.intelligence.run`; the dependency runner exposes `Call`, `Ref`, and `execute`. Conceptual registry dependencies are not an assertion that all kernels participate in live inference.
- The persisted delivery model is trained and chronologically evaluated, and the artifacts include held-out loss, baseline loss, sample counts and archive digest. Model status fails closed when artifact metadata is missing.
- Delivery calibration is not full-match or score calibration. The simplified event taxonomy omits fielding, compound deliveries and several dismissal types. The GRU, Transformer and graph kernels are not production-trained.
- Run `python -m pytest tests intelligence_tests -q` after installing `.[dev,intelligence]`. Tests use controlled inputs, never substitute them for real fixtures.
