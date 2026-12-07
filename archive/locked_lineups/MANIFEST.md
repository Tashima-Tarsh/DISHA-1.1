# Quarantined lineup exports

All 14 original CSV files had identical Git blob SHA `044b9ebaecfee5b1f704a5f98d7a20c6db803088`. The original bytes are retained in `duplicate-lineups.csv`. Original paths:

- `locked_lineups/147931_gpp_lineups.csv`
- `locked_lineups/155541_gpp_lineups.csv`
- `locked_lineups/161190_gpp_lineups.csv`
- `locked_lineups/163671_gpp_lineups.csv`
- `locked_lineups/170723_gpp_lineups.csv`
- `locked_lineups/172681_gpp_lineups.csv`
- `locked_lineups/173040_gpp_lineups.csv`
- `locked_lineups/173411_gpp_lineups.csv`
- `locked_lineups/173941_gpp_lineups.csv`
- `locked_lineups/173950_gpp_lineups.csv`
- `locked_lineups/173957_gpp_lineups.csv`
- `locked_lineups/173967_gpp_lineups.csv`
- `locked_lineups/173971_gpp_lineups.csv`
- `locked_lineups/173973_gpp_lineups.csv`

All 14 JSON files are retained under this directory with original filenames. Sampled `147931_gpp_lineups.json` identifies a South Africa–Australia Test but contains India–Zimbabwe women's lineup players and scenarios. The matching CSV content repeats across all 14 fixture IDs. This is a demonstrated cross-fixture integrity issue, not reliable match evidence. Do not use these artifacts for live or historical model validation without independent reconciliation.

Source commit: `3b0ab15435dac937bd12ddcae11f3e138e7af433`.
