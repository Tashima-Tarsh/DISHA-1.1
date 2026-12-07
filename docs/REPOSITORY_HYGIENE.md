# DISHA-1.1 repository hygiene audit

Audit baseline: `3b0ab15435dac937bd12ddcae11f3e138e7af433` (2026-12-07). This is a repository layout and evidence-integrity review, not production certification.

## Findings

- 2,715 tracked files, 36 at root, 2,280 under data/. Historical Cricsheet JSON and ZIP inputs dominate file count: 2,183 women's T20 JSONs, 80 women's IT20 JSONs, five match JSONs and an IPL ZIP. The current CI trains and indexes from specific archive paths; retain them.
- Two tracked DuckDB databases total 20,471,808 bytes. The current `gl_engine/web_app.py` explicitly opens both paths. They remain tracked; a future change needs a deterministic rebuild/provisioning contract and API tests before removal.
- 14 identical lineup CSV exports and at least one sampled cross-fixture JSON mismatch. Quarantined all 28 exports and deduplicated the CSV bytes while preserving original paths in the manifest.
- Root fixed-fixture reports, outdated audit/spec documents, manual diagnostics and six developer-path-specific scripts are now archived. Legacy root Python import modules and launchers are retained to avoid breaking CI or callers.
- `.gitignore` now covers frontend dependencies/build outputs, local database files and lineup outputs; tracked database inputs remain exceptions. Docker build excludes the historical archive.
- Existing CI runs primary tests, API smoke, React build/lint, legacy suites and model/evidence tests. No test was run by this audit itself. GitHub branch protection is reported disabled; enabling required checks is a separate repository settings change.

## Follow-up gates

1. Verify CI and deployment behavior, including database provisioning (the existing Docker ignore already excludes both database files).
2. Replace Windows-only maintenance scripts with tested, portable, explicit offline data tooling if needed.
3. Consolidate three engines only after checking scoring parity, public imports, API and model contracts.
4. Migrate datasets to versioned external storage or a reproducible archive only after verifying checksums, licenses, offline training, and deployment inputs.
5. Investigate whether any runtime or external client consumes the quarantined lineup paths; code-search returned no results even for a known database reference, so absence of consumers is not established.
6. Review old documents for outdated claims; do not treat historical certification statements as current.
