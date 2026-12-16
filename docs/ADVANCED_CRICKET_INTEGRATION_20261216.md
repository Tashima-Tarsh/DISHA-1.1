# Advanced cricket integration evidence — 2026-12-16

This is the verified scope of PR #134 and PR #135. It does not claim that every
provider, competition or scientific promotion is complete.

## GitHub / AWS

- PR #134 merged at `108a006dcafd62b025fa10103411b6618c8adbfd`.
- PR #135 merged at `22b4f812b8759e1e09aae0572702c6e7b522700f`.
- Final AWS runtime build `a4b0cf18-b59e-4dfe-b9ad-16d25b5bf157`: SUCCEEDED.
- Final AWS frontend build `6b725b68-62ee-4702-8e4d-1c8daa23c6bf`: SUCCEEDED.
- Lambda `disha-cricket-model-runtime-Handler-2WZtavKLnTpb`: version 12.
- Public `/api/health`: HTTP 200, serving `22b4f812b8759e1e09aae0572702c6e7b522700f`.
- Public `/release.json`: same revision, `PUBLISHED_RESEARCH_ONLY`.
- Frontend build/lint: passed. Full suite: 891 passed, 4 skipped.
- Actual MCP SDK tests: 6 passed.
- All 9 GitHub CI jobs for the merged revision passed.

## Verified upstream and sources

### SportScore — WORKING_VERIFIED
- Developer/API/MCP docs: https://sportscore.com/developers/api/ and
  https://sportscore.com/developers/tutorials/claude-sports-assistant/
- Anonymous documented REST, visible “Powered by SportScore” attribution required.
- Real `/api/v1/fixtures/?sport=cricket` request: 29 fixtures for 2026-12-16.
- Fixture ID, competition, teams, score/status and start time returned.
- Venue, format, gender, squads, playing XI, toss and scorecards remain null when
  unsupported; nothing is inferred.
- Native REST MCP implemented; official stdio MCP transport is documented but
  not hosted in AWS.
- Code: `gl_engine/providers/sportscore.py`, `provider_research_mcp.py`,
  `frontend/src/components/ProviderEvidence.tsx`.

### Sportmonks Cricket — AUTHORIZATION_REQUIRED
- Docs: https://docs.sportmonks.com/cricket/ and
  https://docs.sportmonks.com/v2/cricket-api/relationships/scoreboards
- Token required even for documented free-plan competitions.
- Adapter preserves venue, toss, lineup, balls, batting and bowling when present.
- No token configured and no subscription purchased. No live request claimed.
- Code: `gl_engine/providers/sportmonks.py`, contract tests.

### TheSportsDB — WORKING_VERIFIED (metadata only)
- Docs: https://www.thesportsdb.com/api.php
- Real competition metadata request: 5 cricket records.
- Adapter does not claim fixture, XI, toss or scorecard coverage.
- Code: `gl_engine/providers/thesportsdb.py`.

### Cricsheet BBL — WORKING_VERIFIED
- Sources: https://cricsheet.org/downloads/ and
  https://cricsheet.org/format/json/ and https://cricsheet.org/register/
- New BBL archive: `f85f2b1031991151f0fe38ba879f46d2b63e1b0ce6929665c288752a90ae4732`.
- New immutable derived-v3 bundle:
  `gl_research/bbl/cricsheet/7f3754ce9d82f94d/derived-v3/`.
- 661 accepted matches, 153,098 deliveries, 148,070 legal deliveries, 547 players,
  654 registry players, 26 venues, 23 registry venues, 0 WBBL records.
- Four records with source free-hit/dismissal conflicts are explicitly excluded,
  with original IDs and hashes retained. All other historical removals rejected.
- Two newly added source matches identified, but both new 2026 fixtures list 12
  players per side. They do not pass the two-eleven confirmed-XI gate; no
  substitute/supersub is silently promoted.
- Existing other competitions remain separate work; they are not relabeled BBL.

### Open-Meteo — WORKING_VERIFIED
- Docs: https://open-meteo.com/en/docs/single-runs-api and
  https://open-meteo.com/en/docs/historical-forecast-api
- Real ECMWF single-run request: 168 hourly venue records.
- Conservative availability delay enforced, run initialization is not treated
  as publication time. Missing probabilities remain null.
- Dew point is not labeled pitch dew; weather is not promoted as a model feature.
- Code: `gl_engine/providers/open_meteo.py`.

### Wikipedia — WORKING_VERIFIED
- API: https://www.mediawiki.org/wiki/API:Main_page
- Real BBL query returned 3 attributed records with source modification time.
- Results are `UNCONFIRMED_BACKGROUND_RESEARCH`; no XI/toss/availability claim.
- GNews, NewsData, Currents, Mediastack and Guardian: `AUTHORIZATION_REQUIRED`.
- Code: `gl_engine/providers/news_research.py`.

### OpenAlex — WORKING_VERIFIED
- API: https://docs.openalex.org/
- Real search returned 2 citations with DOI, author and retraction metadata.
- Literature discovery does not validate or promote models.
- arXiv, Semantic Scholar, Crossref and Hugging Face discovery are not marked
  complete in this batch.
- Code: `gl_engine/providers/literature.py`.

### Player outcome uncertainty — WORKING_VERIFIED
- Code: `gl_engine/player_outcome_uncertainty.py`
- BBL cutoff `before=2024-01-01`: 554 matches, 124,262 legal deliveries.
- Reports observed dot-ball, boundary, batter-dismissal and bowler-credited
  wicket rates with Jeffreys intervals. Not a calibrated forecast.

## Existing model benchmark — ALREADY_INTEGRATED

- Corrected 43-feature LightGBM candidate evaluated against a baseline on
  chronological match-separated partitions. Test log loss 1.575027 versus
  baseline 1.614739; test Brier 0.727944 versus 0.744628.
- Promotion remains false. Full-match fantasy, contest calibration and
  independent future-competition validation are incomplete.
- No additional XGBoost, CatBoost, PyMC, NumPyro, JAX, Optuna, Ray, Polars,
  Arrow or SHAP dependency was added without a measured need.
- The malformed existing results JSON remains immutable; a valid research copy
  with unchanged metrics and recovery provenance was created separately.

## Historical replay — WORKING_VERIFIED for bounded historical execution

- Fixture `897763`, four simulations, seed 42, HTTP 200.
- Same seed reproduces prediction; seed 43 changes it.
- Result persisted and read back under an isolated test owner.
- Model: authorized existing
  `models/v1/10359339291d8d627b73e69799a85f15b5ddb49d0629ca0b29c7deb139230ec0/b9e953770c5a278774762bbea905b361d6126111/disha-cricket-model-training-55032427-d6ab-4a27-965f-ae7d8a3d108c/male`
  (evaluated, not certified; cutoff `2026-12-04`).
- The replay is not a future-holdout, BBL readiness or live-XI claim.

## Frontend and authentication

- Authenticated SportScore provider-evidence panel and `/api/model/provider-fixtures`
  endpoint deployed. Lambdas return 403 without Cognito identity.
- AWS identity/persistence contracts tested; no interactive browser Cognito
  session was independently performed.
- Existing research and conditional workspace persistence continue to pass.

## Follow-up IPL and Hundred evidence — 2026-12-16

- PR #137 merged `cd277f72df6549b7f404050e64a44a0ff7cf961b` after 892 passed,
  4 skipped tests. Warehouse now tracks batter balls faced, bowling legal balls
  and matchup legal balls separately, while excluding byes/legbyes/penalty from
  bowler-conceded runs.
- IPL archive SHA-256 `5757e04287179767ff8495f02902bd13812b9572ec8fa2ac1347ec2e9c6d4709`:
  1,243 matches, 295,557 deliveries, 736 batters, 576 bowlers, zero missing
  registry identities. Raw archive and summary are stored immutably at
  `gl_research/ipl/cricsheet/5757.../evidence-v1/summary.json`.
- The Hundred Men's Competition: 201 matches, 38,777 deliveries, zero missing
  registry identities. Existing `format_rules.replay_rules` recognizes 20
  five-ball sets; no ordinary 20-over model is claimed. Summary stored at
  `gl_research/hundred/cricsheet/5b1.../evidence-v1/male-summary.json`.
- These evidence summaries do not retrain or promote a new model.

### Other competition evidence — verified observed records

Source archive `5b1adf2727a536539c2e4d21957bedceaf1252b808b2282237f062f1d68f0b42`
except IPL. All cohorts have zero missing registry identities in the validated
warehouse accounting. These are observed historical summaries, not certification.

| Cohort | Matches | Deliveries | Immutable AWS summary |
|---|---:|---:|---|
| International League T20 | 164 | 38,619 | `gl_research/domestic-t20/cricsheet/5b1.../evidence-v1/summary.json` |
| SA20 | 130 | 29,011 | same domestic summary |
| Pakistan Super League | 357 | 83,749 | same domestic summary |
| Caribbean Premier League | 445 | 103,694 | same domestic summary |
| Bangladesh Premier League | 469 | 111,198 | same domestic summary |
| Lanka Premier League | 143 | 32,883 | same domestic summary |
| Men's international T20 | 3,679 | 826,633 | `gl_research/international/cricsheet/5b1.../evidence-v1/male-summary.json` |
| Men's international ODI | 2,648 | 1,404,579 | same international summary |

## Remaining

1. Historical evidence coverage completed for IPL, ILT20, SA20, PSL, CPL, BPL,
   LPL, The Hundred and source-declared men's international T20/ODI cohorts.
   Counts and immutable summary locations are recorded below; model promotion is
   not implied.
2. Host SportScore stdio MCP in the approved AWS agent architecture, if needed.
3. Add authorized Sportmonks, subscription-news, weather and literature adapters
   only when credentials/access are supplied.
4. Complete independent scientific promotion review, full-match fantasy replay,
   contest calibration and any weather-feature promotion.
5. Verify a real interactive browser Cognito journey and final UX acceptance.

## Final public provider and deployment evidence — 2026-12-16

- PR #140 merged `6243cf23357586101d65432858352757b3ab8172`.
- PR #141 merged `f97ca858c293bae2aad3a675e6b448cdd09769c9`.
- Full regression: 898 passed, 4 skipped. All nine GitHub CI jobs passed.
- AWS runtime build `9f9475a2-e98d-4368-b846-1a26a9f72cf1`: SUCCEEDED.
- AWS frontend build `6a9b7861-9fb3-43b5-b0d2-9ad65ef6af49`: SUCCEEDED.
- Lambda version 13 deployed. Public health and frontend release both serve
  `f97ca858c293bae2aad3a675e6b448cdd09769c9`.
- Readiness restored to HTTP 200 `RESEARCH_SERVICE_READY_NOT_PRODUCTION_CERTIFIED`
  using the existing full-digest evaluated model inventory. All four model
  cohorts are available; no IAM policy was changed and no model was promoted.
- Live provider fixtures: 29 actual records with attribution.

| Upstream | Verified status and actual evidence |
|---|---|
| NASA POWER | WORKING_VERIFIED; 240 hourly reanalysis parameter observations; not a forecast or pitch measurement |
| arXiv | WORKING_VERIFIED; bounded real citation search, DOI/source preservation |
| Crossref | WORKING_VERIFIED; real DOI/authorship/citation metadata |
| RainViewer | WORKING_VERIFIED; 13 radar history frames, no nowcast frames in the measured response; not venue rainfall evidence |
| MET Norway | WORKING_VERIFIED; 92 hourly forecast records with source units and timestamps |
| Hugging Face | WORKING_VERIFIED; 3 model metadata records, licences preserved; no download, execution or deployment |
| Semantic Scholar | AUTHORIZATION_REQUIRED / rate limited; actual HTTP 429, no fabricated success |
| Other keyed weather/news services | AUTHORIZATION_REQUIRED; no credentials purchased or invented |
| Numerical libraries | ALREADY_INTEGRATED where used; no unbenchmarked dependency added |
| SportScore official stdio MCP | IMPLEMENTED_TEST_PENDING; official transport documented, AWS hosting not completed |

Interactive browser Cognito login and full-match fantasy/contest certification
remain unverified. The final public status is research-only, not a win guarantee,
live-XI confirmation, pitch-dew conclusion or certified statistical edge.
