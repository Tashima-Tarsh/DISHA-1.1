# ILT20 Season 5 integration — verified research evidence
Date: 2026-12-06. Target DISHA-1.1. Private user-supplied seed snapshot: SHA-256 b009c4f1d1ec156abfeae67a3a4fb97badbb62c55c11af4f97dd4338ed74729c; cutoff 2026-12-06T15:10:00+05:30. Stored verbatim in private S3 under research/ilt20/seed/v1/<sha>/snapshot.json. No private uploaded document copied into public repository.

Warehouse: validated Cricsheet digest 10359339291d8d627b73e69799a85f15b5ddb49d0629ca0b29c7deb139230ec0 through 2026-12-04. 152 ILT20 matches, 35,716 deliveries including super overs; season counts 32,34,34,34,18. Historical official fixture-universe completeness not certified. Seed 6 franchises, 145 opening-day squad entries, 34 fixtures, 19 completed at cutoff, 15 scheduled. Standings W/L counts consistent with seed summaries, NRR not independently reconciled.

Reconciliation: 18 of 19 completed summaries matched by teams/date, runs, wickets, legal balls and winner; match 9 winner confirmed via super-over delivery totals (DV 7, MIE 9) despite null warehouse winner. No conflicts in these compared fields. Match 19 December 5 summary-only, no individual scorecard or deliveries imported. Match 20 onward remain seed schedule status, not a live feed. Official match-center references: https://www.ilt20.ae/match-center/season5/55492/abu-dhabi-knight-riders-vs-gulf-giants and https://www.ilt20.ae/match-center/season5/55493/mi-emirates-vs-sharjah-warriorz. Official opening roster: https://www.ilt20.ae/news/ilt20-season-5-squads-at-a-glance-season-opens-tonight. Official pages not bulk imported.

S3 private reconciliation report research/ilt20/reconciliation/v1/<seed_sha>.json; candidate identity report research/ilt20/identity-candidates/v1/<seed_sha>.json. Register exact normalized name candidates: 84 unique, 8 ambiguous, 53 unresolved. Unique candidates are not independently verified identities. No playing XI asserted from squad data.

Executed Athena research outputs:
- coverage 9dcbeb04-1da1-4807-961e-f01d1dd61dcc
- innings ee79d13f-16c2-4d1e-82dd-e7829165da46
- super over 849e965d-abd8-49a0-8832-fee803bd2898
- venue ea2f2764-5062-4dd5-aa7e-aa596afccd72
- season form cacaef42-464d-4503-bd08-4e4680c7b55b
- matchups b48990d8-6725-4928-a5a3-f95ba3405625
- backtest 5418ecdf-26dd-4587-b66b-52726972b4ea
- roster 78b2f97d-d615-4d86-b816-3e3c2718dd28

Backtest: 309 listed-player match rows from 18 Season 5 matches, min five prior ILT20 observations within 730 days, same-date and future outcomes excluded. Mean prior n=14.906. Runs MAE 9.924, credited wickets MAE 0.453. Conditional on observed listed players, not independent pre-match XI prediction or complete fantasy score/contest validation. Venue first-innings averages: Dubai 159.855 (69), Abu Dhabi 166.653 (49), Sharjah 155.5 (34). No pitch/dew inference.

No new cloud services or active production API changes. AWS queries used existing workgroup. Open-source data attribution: Cricsheet / Stephen Rushe, ODC-BY 1.0. No unauthorized source extraction. New code and SQL in this PR; existing frontend/domain untouched. Match-specific optimization awaits actual selected fixture, platform roster/credits/ownership/C/VC and contest constraints, independent XI/toss and verified scoring. No promised winnings. Full scorecards, December 5+ refresh, identity collisions, independent live provider, full fantasy and contest outcomes, API/UI integration, CI remain release gates.
