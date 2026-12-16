# Upstream implementation record — 2026-12-16

Scope: historical data integrity. Base: 1771ea3e2beaed0464da31cd3a40786e7f1d8b5d. This is a partial integration, not certification or deployment.

| Source | Current evidence / action |
| --- | --- |
| [CRIC-LAB](https://github.com/ChirjivSingh/CRIC-LAB) | Existing paired validation design in `gl_engine/intelligence/upstream_scientific_validation.py`; new structural eligibility checks in `universal_registry.py`, informed by `src/data_validation.py` blob `4458d563b08cd6f0a4ecee559ea3a91b41a86328`. MIT licence inspected. |
| [Cricket Intelligence Lab](https://github.com/HalcyonVector/Cricket-Intelligence-Lab) | Canonical nested registry and modern wicket-list handling independently adapted in `gl_engine/cricsheet_ingestion.py`, informed by `packages/etl/cil_etl/parse.py` blob `01b9deb0940d3eae1aa36bc2124aa2e6c9107dfa`. MIT licence inspected. No external data imported. |
| [XIthSense](https://github.com/vincenzo-afk/xithsense) | Existing pinned submodule and ingestion/adapter code; ingestion correctness fixes in this change. Broader integration remains partial. |
| [Cricket-IQ](https://github.com/Anurag9557/cricket-iq) | Existing research-only comparison and reliability design attribution in upstream_scientific_validation.py. No new upstream integration in this change. |
| [Cricdata](https://github.com/arnavbonigala/cricdata) | Existing dependency cricdata==0.3.2 in pyproject.toml; runtime usage not requalified here. |

Regression coverage: `intelligence_tests/test_upstream_data_integrity.py`. No new services, dependencies, credentials, model fitting, data migration or contest qualification. The historical parser keeps the existing normalized first-wicket columns; the complete source wicket list remains in raw records. Existing persisted records are not rewritten. Delivery IDs are deterministic for newly parsed data. Legacy surrogate player IDs are retained; canonical Cricsheet IDs are now extracted correctly. Archive audit groups actual cohorts and reports invalid records, duplicates and unmatched filters without inflating sample size.

Subsequent source-by-source implementation and equivalent-capability evidence is recorded in `docs/UPSTREAM_REMAINING_INTEGRATION_20261216.md`.

The following sources were unverified at this earlier checkpoint (not a claim that equivalent native functionality was absent):

- https://github.com/MuhammadAsad29/CricIQ
- https://github.com/cricketlogic/cricketlogic
- https://github.com/mavaali/cricket-mcp
- https://github.com/asaraog/mcp-cricket
- https://github.com/patilamay/cricstats
- https://github.com/Ari-Adaikalam/The-Ultimate-Ball-by-Ball-Cricket-Dataset
- https://github.com/Manishrdy/SimCricketX
- https://github.com/TheJaiv/CricVerse
- https://github.com/sachin-dul/openIPL
- https://github.com/codophobia/CricketScorePredictor
- https://github.com/Pranav-by/Cricket_Match_Prediction
- https://github.com/ctford/wicketworm
- https://github.com/Viraj97-SL/CricOracle2026
- https://github.com/gmalbert/cricket
- https://github.com/Yathxrth/CricPredict
- https://github.com/pradeepverms/CricketBrain-AI
- https://github.com/kpandeymabglesh-1224/cricket-match-simulator
- https://github.com/Akai333/fantasy-cricket-xgboost
- https://github.com/chanzer0/NFL-DFS-Tools
- https://github.com/himmatsgrewal/pitchnama

Doosra: prior project documentation records licence restriction; no code copied. vkamboj07/cricket-analysis: prior fetch returned 404; no code copied.

No source is marked fully integrated merely because it was reviewed. CI and deployment require separate verified evidence.
