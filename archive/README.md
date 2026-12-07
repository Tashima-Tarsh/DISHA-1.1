# Historical archive — not runtime data

These files are retained for audit and reproducibility of past repository work, not for live match analysis. Their statements and outputs have not been independently validated.

- `audits/`: October 2026 audits of the earlier Cricket repository. They are not current DISHA-1.1 certification.
- `specifications/`: historical Dream11 Edge build specification, not a current release guarantee.
- `fixture-reports/`: fixed-fixture reports and retired Predict-11 exports.
- `diagnostics/`: old manual integration diagnostic outside the maintained test collection; may need external credentials.
- `scripts/`: old Windows-path-specific data scripts and venue probe; some mutate existing databases. Do not execute them as deployment steps.
- `locked_lineups/`: quarantined fixture exports. Duplicate CSV content is stored once with all original paths recorded in the manifest. JSON files are retained byte-for-byte.

The root application entry points, source modules and historical Cricsheet inputs remain in place. Recover original paths from the parent commit if needed for forensic work, not as production inputs.
