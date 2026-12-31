<div align="center">

# DISHA 1.1 · STRIKE//OS

### Your AI cricket coach for evidence-first match preparation.

**Open-source cricket analytics, ball-by-ball prediction, match simulation, and fantasy cricket lineup research—built on historical evidence, not dressing-room guesswork.**

**[Open the public cricket coach](https://disha1-1.thenitishkr.in/)** · Matchday research and public saved records require no login. Private workspaces and research administration remain protected; do not put private information in public research records.

**Keywords:** `cricket-analytics` · `cricket-prediction` · `ipl-analytics` · `t20-cricket` · `fantasy-cricket` · `dream11-team-prediction` · `ball-by-ball-analysis` · `sports-data-science` · `machine-learning` · `fastapi` · `react`

[Why DISHA](#why-disha) · [The playbook](#the-playbook) · [Architecture](#architecture--complete-backend-wiring) · [ER model](#data-architecture--er-diagram) · [Quick start](#quick-start) · [Documentation](docs/README.md)

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![React 19 + TypeScript](https://img.shields.io/badge/React_19-TypeScript-149ECA?logo=react&logoColor=white)](frontend/package.json)
[![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)](gl_engine/web_app.py)
[![Cricsheet data](https://img.shields.io/badge/Cricsheet-ball--by--ball_data-2E7D32)](https://cricsheet.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-F4B400.svg)](LICENSE)

</div>

> **A note from the coach:** Talent matters. Preparation matters more. Before we talk about matchups, scenarios, or a fantasy XI, I want three things on my desk: **the confirmed playing XIs, the batting-first call, and every relevant ball these players have played before.** No evidence? We go back to the video room. We do not invent a team sheet.

---

## Why DISHA?

Most cricket prediction tools hand you a number and ask for trust. **DISHA (STRIKE//OS) is an open-source AI cricket coach and cricket intelligence workstation that shows its working.** It combines Cricsheet ball-by-ball data, machine learning, chronological model validation, Monte Carlo match simulation, player matchup research, and constrained fantasy lineup optimization in one Python and React project.

Whether you are studying an IPL matchup, building a Dream11 prediction model, exploring T20 strategy, learning sports data science, or researching fantasy cricket team construction, DISHA gives you a transparent place to test the thinking.

### Built for

- **Cricket analysts** exploring player matchups, batting roles, bowling workloads, and phase-wise T20 tactics.
- **ML engineers** who want a reproducible sports-prediction pipeline with real historical data and honest evaluation.
- **Fantasy cricket researchers** testing scenario-based Grand League lineup ideas—not copying a supposed “winning team.”
- **Developers** looking for a FastAPI cricket API, a React analytics dashboard, DuckDB archives, and OR-Tools optimization.

## The playbook

A good coach works from the first ball backwards. DISHA follows the same discipline.

```mermaid
flowchart LR
    A["Historical scorecards<br/>Cricsheet ball-by-ball data"] --> B["Delivery intelligence<br/>9-event probability model"]
    B --> C["Chronological evaluation<br/>train · calibrate · test"]
    D["Confirmed XIs + toss<br/>explicit fixture evidence"] --> E["Match scenarios<br/>seeded Monte Carlo simulation"]
    C --> E
    E --> F["Coach's report<br/>auditable JSON"]
    F --> G["Fantasy research<br/>CP-SAT lineup constraints"]
```

| Coach’s question | What DISHA brings to the meeting |
| --- | --- |
| **What usually happens on this kind of delivery?** | A multiclass delivery model estimates probabilities for dot balls, 1s, 2s, 3s, fours, sixes, wickets, wides, and no-balls using batter, bowler, phase, and free-hit context. |
| **Can we trust the model beyond its training score?** | Training, calibration, and testing are separated by match date. Artifacts retain archive digests, sample counts, held-out log loss and multiclass Brier score, plus a training-frequency baseline. |
| **Who is likely to face the tough overs?** | An optional historical evidence index resolves player identities, estimates batting entry positions, and models eligible bowling workloads from observed opportunities. |
| **How could this confirmed match unfold?** | A seeded, simplified match simulator turns delivery probabilities into scenario distributions for an explicitly supplied fixture. |
| **How do we build a legal fantasy XI?** | The local and Cognito routes use OR-Tools CP-SAT for lineup size, roles, side caps, credits, captain/vice-captain choices, locks, exclusions, and portfolios. Cloud lineup research adds SciPy HiGHS and joint-scenario optimization under caller-supplied rules. |
| **Can I inspect the decision?** | FastAPI endpoints expose model status and persisted reports. The React workspace keeps fixture preparation, evidence, analysis, and research together. |

### The non-negotiables

**No fake fixtures. No silent synthetic substitutes. No borrowed form from another match. No promised Rank 1.**

Missing or incompatible evidence stops the direct intelligence path. That is not a failed coaching session; it is the right call.

## Architecture & complete backend wiring

### Read this before tracing a request

DISHA has **three connected but distinct request paths**. They are not three aliases for one FastAPI router:

| Path | Entrypoint and transport | Main evidence and persistence |
| --- | --- | --- |
| **Local / admin FastAPI workstation** | `internal/runtime/run_server.py` → Uvicorn → `gl_engine.web_app:app`. Browser and HTTP clients use `/api/*`; admin mutations use `CRICKET_ADMIN_TOKEN`. | SQLite custom fixtures and free observations, DuckDB history, JSON model/team/report artifacts. |
| **FastAPI Cognito match workflow** | The same `gl_engine.web_app:app` exposes `/api/v1/match/*` and `/api/v1/lineup/*` with Cognito Bearer ID tokens. | DynamoDB match/team state and S3 intelligence/optimization artifacts. |
| **Deployed cloud research workspace** | React `VITE_CRICKET_CLOUD=true` → CloudFront `/api/history/*` and `/api/model/*` → unified API Gateway with separate historical and model Lambda integrations. **These routes do not pass through `gl_engine.web_app:app`.** Public matchday and saved records use a dedicated public owner; private workspaces remain Cognito-protected. | Versioned S3 warehouse, Athena/Glue history, pinned S3 models, owner-scoped S3 workspaces and research records. |

The primary Python intelligence implementation is shared: the local CLI/API and Lambda runtime both call `gl_engine.intelligence.pipeline.analyze_fixture`. The `/api/v1/match` lifecycle and the library-only `MatchPipeline` class are separate implementations—not one state machine. `edgeforge/` and `dream11-edge/` are compatibility packages, not routers mounted in the main app. The browser-facing frontend has separate local and cloud entry modes; the Cognito `/api/v1/match` workflow is a distinct API workflow, not the CloudFront `/api/model` Lambda path.

### System architecture

```mermaid
flowchart TB
    subgraph CLIENTS["Clients and evidence sources"]
        UI["React 19 + TypeScript<br/>local and cloud workspaces"]
        CLI["Python CLI<br/>train · index-evidence · analyze"]
        ADMIN["Admin API client<br/>CRICKET_ADMIN_TOKEN"]
        COG["Cognito ID token<br/>JWKS / API Gateway claims"]
        CS[("Cricsheet JSON / ZIP<br/>historical scorecards")]
        PUB["Permitted public observations<br/>browser · toss · XI · scorecard"]
    end

    subgraph LOCAL["Local FastAPI / Docker path"]
        UV["internal/runtime/run_server.py → Uvicorn<br/>gl_engine.web_app:app"]
        MW["CORS · security headers<br/>1 MiB limit · 240 requests/min/IP<br/>provenance headers"]
        ROUTES["Registered API routers<br/>intelligence · match · teams<br/>health · matches · optimization<br/>portal · oracle · fusion · stable v1"]
        STATIC["frontend/dist assets + SPA fallback<br/>registered after API routers"]
        UV --> MW --> ROUTES
        ROUTES --> STATIC
    end

    subgraph SERVICES["Application services"]
        FIX["CustomFixture validation<br/>UniversalMatchEngine"]
        WORK["Cognito match workflow<br/>DynamoDbStore"]
        INTEL["analyze_fixture<br/>identity + opportunity + coverage gates"]
        SIM["BallByBallGenerativeSimulator<br/>seeded joint samples"]
        OPT["ORToolsCricketOptimizer<br/>CP-SAT lineup portfolios"]
        SCORE["Fantasy scoring<br/>evidence scoring + backtesting"]
        FIX --> OPT
        WORK --> OPT
        INTEL --> SIM --> OPT
    end

    subgraph STORES["Persistence and analytical evidence"]
        SQLITE[("SQLite<br/>fixtures · free_snapshots<br/>free_fixtures · free_recommendations")]
        DUCK[("DuckDB archives<br/>matches · deliveries")]
        DDB[("DynamoDB<br/>match states · saved teams")]
        FILES[("Local JSON<br/>models · evidence · reports<br/>saved_gl_entries.json")]
        S3[("S3<br/>raw + normalized evidence<br/>intelligence + optimization artifacts")]
    end

    subgraph AWS["CloudFront research deployment"]
        CF["CloudFront viewer router<br/>/api/history/* → unified model origin (history resource)<br/>/api/model/* → model origin"]
        AGW["API Gateway authorization<br/>Cognito claims / IAM as configured"]
        HIST["Historical query Lambda<br/>infra/aws/historical-research-api.json"]
        MODEL["research_runtime_handler.py<br/>workspace · analyze · lineup · records"]
        ATH[("Athena + Glue catalog<br/>immutable source digest")]
        CLOUDS3[("S3 warehouse + pinned artifacts<br/>private-research/v1/OWNER")]
        CF --> AGW
        AGW --> HIST --> ATH
        AGW --> MODEL --> CLOUDS3
        ATH --> CLOUDS3
    end

    UI --> UV
    ADMIN --> UV
    CLI --> INTEL
    COG --> WORK
    CS --> DUCK
    CS --> INTEL
    PUB --> SQLITE
    ROUTES --> FIX
    ROUTES --> WORK
    ROUTES --> INTEL
    ROUTES --> SCORE
    FIX --> SQLITE
    FIX --> DUCK
    WORK --> DDB
    WORK --> S3
    INTEL --> FILES
    SIM --> FILES
    OPT --> FILES
    UI --> CF
```

### FastAPI registration and request order

The actual wiring in [`gl_engine/web_app.py`](gl_engine/web_app.py) is:

1. Create the app and install provenance handling.
2. Register `/api/intelligence/*`.
3. Register `/api/v1/match/*` and `/api/v1/lineup/*` (Cognito + DynamoDB/S3).
4. Add CORS, request-size, rate-limit, and security-header middleware.
5. Register every router in `routes.ALL_ROUTERS`, then the stable `/api/v1/*` facade.
6. Mount `/assets` and the SPA catch-all **after APIs** when `frontend/dist` exists. Unknown `/api/*` requests return 404; frontend routes return `index.html`.

```mermaid
flowchart LR
    R["Browser / API request"] --> M["FastAPI middleware"]
    M --> D{"Route family"}
    D -->|"api/intelligence/*"| I["intelligence.api<br/>model status · analyze · saved report"]
    D -->|"api/v1/match/*"| W["match_workflow.py<br/>Cognito session → per-user state"]
    D -->|"api/v1/lineup/*"| T["teams.py<br/>confirmed roster → CP-SAT → saved team"]
    D -->|"health · matches · optimization<br/>portal · oracle · fusion"| A["routes.ALL_ROUTERS"]
    D -->|"remaining api/v1/*"| V["api_v1.py<br/>scoring · fixtures · optimize<br/>evaluation · free intake"]
    D -->|"non-API frontend path"| S["Static assets / SPA fallback"]
    I --> X["Pydantic + evidence validation<br/>HTTP 401/404/409/422/503 as applicable"]
    W --> X
    T --> X
    A --> X
    V --> X
    X --> O["JSON / CSV / HTML response<br/>provenance retained"]
```

| Router family | Source | Responsibility |
| --- | --- | --- |
| Intelligence | [`intelligence/api.py`](gl_engine/intelligence/api.py) | Model catalog/status, admin fixture analysis, persisted report retrieval |
| Cognito match lifecycle | [`match_workflow.py`](gl_engine/match_workflow.py) | Register, player pool, toss, XI, matchups, pre/post-toss research, GL optimization |
| Cognito lineups | [`teams.py`](gl_engine/teams.py) | Confirmed-XI CP-SAT optimization, one-best-GL, saved team validation/readback |
| Stable v1 | [`api_v1.py`](gl_engine/api_v1.py) | Readiness, scoring, fixtures, optimizer delegation, evaluation, free evidence intake |
| Matches | [`routes/matches.py`](gl_engine/routes/matches.py) | Discovery, explicit fixture ingestion, unified state, venues, archives, deliveries |
| Optimization | [`routes/optimization.py`](gl_engine/routes/optimization.py) | Forecasts, CP-SAT, exports, analyst queries, simulations, local saved teams |
| Health / Oracle / Portal / Fusion | [`routes/`](gl_engine/routes/) | Health, guarded telemetry, interactive portal, fusion and trigger compatibility routes |

### Complete local match-to-lineup flow

```mermaid
sequenceDiagram
    autonumber
    actor Coach as Coach / authorized client
    participant API as FastAPI routes
    participant Store as FixtureStore + SQLite
    participant Engine as UniversalMatchEngine
    participant Duck as DuckDB history
    participant Model as Projection + matchup services
    participant Solver as OR-Tools CP-SAT

    Coach->>API: POST /api/match/ingest + admin token
    API->>API: Pydantic validates CustomFixture
    API->>Store: Upsert fixture JSON by fixture ID
    Store-->>Engine: Reloaded at initialization without a default match
    Coach->>API: GET /api/state with explicit match_id
    API->>Engine: Resolve this exact fixture and reject unknown IDs
    Engine->>Duck: Read-only player aggregates and cross-team H2H
    Duck-->>Engine: Observed deliveries only with empty evidence preserved
    Engine->>Model: Build heuristic profiles / battles
    Model-->>Engine: Estimates kept separate from observations
    Engine->>Solver: Players, credits, roles, scenarios, constraints
    Solver-->>API: Feasible lineup portfolio or explicit infeasibility
    API-->>Coach: Unified state with provenance
    Coach->>API: GET /api/ortools/optimize with explicit match_id
    API->>Solver: Locks, exclusions, exposure, C/VC, credit and overlap rules
    Solver-->>Coach: Lineups and explicitly uncalibrated field scenarios
    Coach->>API: GET /api/export/csv with explicit match_id
    API->>Solver: Reuse validated optimization contract
    API-->>Coach: Platform CSV export
```

### Cognito match lifecycle and saved-team flow

```mermaid
flowchart LR
    AUTH["Cognito ID token<br/>verify signature, issuer, audience, expiry"] --> SUB["AuthSession.user_sub"]
    SUB --> REG["POST /api/v1/match/register<br/>DISCOVERED"]
    REG --> POOL["POST /player-pool<br/>PLAYER_POOL_AVAILABLE"]
    POOL --> TOSS["POST /toss<br/>TOSS_RECORDED · user attested"]
    TOSS --> XI["POST /xi/confirm<br/>XI_CONFIRMED · exactly 22"]
    XI --> RESEARCH["Pre-match / post-toss research<br/>supplied H2H + player intelligence"]
    RESEARCH --> OPT["POST /api/v1/lineup/optimize<br/>or /match/gl/optimize"]
    OPT --> SAVE["POST /api/v1/lineup/teams/save<br/>revalidate XI, roles, credits, leaders"]
    SAVE --> READ["GET /teams/saved/{team_id}<br/>same user + match + team"]
    REG <--> DDB[("DynamoDB match states<br/>PK=MATCH#id · SK=USER#sub")]
    SAVE <--> TEAMS[("DynamoDB saved teams<br/>PK=USER#sub · SK=MATCH#id#TEAM#id")]
    RESEARCH -. "best-effort archive" .-> S3[("S3 intelligence artifacts")]
    OPT --> S3O[("S3 optimization artifact<br/>/match/gl/optimize persists required output")]
```

`confirmed_roster()` rechecks the match ID, user boundary, toss, lifecycle, and confirmed 22 on every protected optimization/save call. S3 archive failure for pre/post-toss research is logged without pretending it succeeded; failure to persist the `/api/v1/match/gl/optimize` artifact returns 503.

### Shared delivery-intelligence and cloud lineup flow

```mermaid
sequenceDiagram
    autonumber
    actor User as Coach / CLI / cloud UI
    participant Bind as Local artifacts or Lambda manifest binding
    participant Pipe as analyze_fixture
    participant Evidence as Evidence index + DeliveryModel
    participant Sim as Seeded match simulator
    participant Report as Atomic JSON / private S3 record
    participant Lineup as Cloud lineup and joint optimizers

    User->>Bind: Explicit fixture + gender/format + simulations + seed
    Bind->>Bind: Resolve exact model/evidence cohort<br/>check manifest, archive digest and cutoff
    Bind->>Pipe: Validated Fixture + installed artifacts
    Pipe->>Evidence: Resolve canonical identities, batting entry and bowling workload
    Evidence-->>Pipe: Historical estimates or precise rejection
    Pipe->>Evidence: require_coverage(22 players + bowlers)
    Pipe->>Sim: Confirmed batting-first XIs + opportunities
    Sim-->>Pipe: Joint player samples, innings ledgers, team totals
    Pipe->>Report: Means, quantiles, covariance and provenance<br/>predictive_validation=false
    Report-->>User: Saved analysis/report ID
    User->>Lineup: analysis_id + 22-player pool + explicit contest rules
    Lineup->>Report: Load owner-scoped saved analysis
    Lineup->>Lineup: Validate rules and solve XI plus C/VC constraints
    Lineup-->>User: Research lineup and explicit calibration limitations
```

Cloud model analysis permits **2–50 simulations** per request; the direct local CLI permits **2–1000**. The cloud `/api/model/lineup` path uses SciPy HiGHS for additive lineup research and dispatches joint-scenario optimization for compatible saved analyses, whereas the local and Cognito lineup routes use `ORToolsCricketOptimizer` (CP-SAT). Cloud lineup requests load an owner-scoped saved analysis plus caller-supplied contest evidence. The saved-workspace loader may return a fingerprint-matched `conditional_report`; it does not regenerate that research during a GET request.

**Contest-rank scope:** with complete, timestamped opponent lineup evidence observed before the saved forecast cutoff, the cloud joint route can estimate empirical rank outcomes across saved match scenarios. This is explicitly **conditional and not historically calibrated**. It does not establish an official contest rank, guaranteed first place, or a validated probability for the real field.

## Data architecture & ER diagram

### Storage boundaries first

**DISHA is polyglot persistence, not a single normalized SQL database.** `match_id`, `user_sub`, `record_id`, and canonical player IDs connect records logically across stores. Do not assume cross-store transactions, SQL foreign keys, or automatic synchronization.

| Store | Real records and keys | Writer / reader |
| --- | --- | --- |
| Local fixture SQLite | `fixtures(id PK, payload)` | `FixtureStore`; `UniversalMatchEngine` |
| Local free-intake SQLite | `free_snapshots(kind, match_id, digest) PK`; `free_fixtures(match_id) PK`; `free_recommendations(match_id, digest) PK` | Authorized free intake and WBBL report routes |
| DuckDB | `matches(match_id)` and delivery rows keyed logically by match/innings/over/ball | Offline archive builders; read-only analytics |
| DynamoDB match states | `PK=MATCH#{match_id}`, `SK=USER#{user_sub}` | Cognito match workflow |
| DynamoDB saved teams | `PK=USER#{user_sub}`, `SK=MATCH#{match_id}#TEAM#{team_id}` | Validated lineup save/read |
| Local intelligence files | `var/intelligence/{gender[-format]}.json`, `*-evidence.json`, `reports/{match_id}.json` | Shared training and analysis pipeline |
| S3 owner-scoped research | `private-research/v1/{owner}/{record_id}.json`; `.../workspaces/{slot}.json` | Cloud Lambda; immutable records and ETag workspace updates. Public records use the reserved public owner, not a private user's namespace. |
| S3/Athena warehouse | `matches`, `appearances`, `deliveries`, `wickets` beneath an immutable source-digest prefix | Historical ingestion/catalog; historical query Lambda |
| Legacy local saved teams | `data/saved_gl_entries.json`, entry ID in each JSON object | `/api/teams/save` compatibility route; **not DynamoDB** |

### Local SQLite + DuckDB ER

```mermaid
erDiagram
    FIXTURES ||--o{ FREE_SNAPSHOTS : "same match_id · logical only"
    FIXTURES ||--o{ FREE_RECOMMENDATIONS : "same match_id · logical only"
    FREE_FIXTURES ||--o{ FREE_SNAPSHOTS : "same match_id · logical only"
    FREE_FIXTURES ||--o{ FREE_RECOMMENDATIONS : "report generation"
    ARCHIVE_MATCHES ||--o{ ARCHIVE_DELIVERIES : "match_id"

    FIXTURES {
        text id PK
        text payload "CustomFixture JSON: teams, venue, toss, two XIs"
    }
    FREE_SNAPSHOTS {
        text kind PK "browser / toss / xi / scorecard"
        text match_id PK
        text digest PK "SHA-256 of facts excluding capture time"
        text observed_at
        text source_host
        text payload
    }
    FREE_FIXTURES {
        text match_id PK
        text payload "RegisteredFixture JSON"
        text updated_utc
    }
    FREE_RECOMMENDATIONS {
        text match_id PK
        text digest PK
        text status
        text generated_at_utc
        text payload
    }
    ARCHIVE_MATCHES {
        string match_id PK
        date match_date
        string team1
        string team2
        string competition
        string venue
    }
    ARCHIVE_DELIVERIES {
        string match_id FK
        int innings
        int over
        int ball
        string batter
        string bowler
        int runs_batter
        int runs_total
        boolean is_wicket
        string wicket_type
        boolean is_legal_ball
    }
    ARCHIVE_METADATA {
        string source_url
        string license_url
        timestamp synced_at_utc
        int match_count
        int delivery_count
    }
```

The local fixture and free-intake tables use different SQLite databases by default (`data/custom_fixtures.sqlite3` and `var/free_match_intake.sqlite3`). Their connectors above are **logical match-ID associations**, not database-enforced foreign keys. DuckDB archives are external historical evidence, not a source of today's confirmed XI, roles, credits, or ownership. The current `data/` tree does not require DuckDB files to exist; the health endpoint reports them unavailable rather than creating a demo archive.

### Cognito + DynamoDB logical ER

```mermaid
erDiagram
    COGNITO_USER ||--o{ MATCH_STATE : "user_sub in sort key"
    COGNITO_USER ||--o{ SAVED_TEAM : "user_sub in partition key"
    MATCH_STATE ||--|| MATCH_PAYLOAD : "one current JSON payload"
    MATCH_STATE ||--o{ SAVED_TEAM : "match_id embedded in keys"
    MATCH_PAYLOAD ||--|{ POOL_PLAYER : "players[]"
    MATCH_PAYLOAD ||--o{ MATCHUP_RECORD : "matchup_data[]"
    MATCH_PAYLOAD ||--|| TOSS_EVIDENCE : "toss object"
    MATCH_PAYLOAD ||--|| CONFIRMED_XI : "22 player IDs"
    SAVED_TEAM ||--|| LINEUP_PAYLOAD : "validated 11 + distinct C/VC"
    MATCH_PAYLOAD ||--o{ S3_INTELLIGENCE : "user + match prefix"
    MATCH_PAYLOAD ||--o| S3_OPTIMIZATION : "/match/gl/optimize · user + match prefix"

    COGNITO_USER {
        uuid sub PK "verified token claim"
    }
    MATCH_STATE {
        string partition_key PK "MATCH match_id"
        string sort_key "USER user_sub"
        string match_id
        string user_sub
        string lifecycle_state
        json payload
        datetime updated_at
    }
    SAVED_TEAM {
        string partition_key PK "USER user_sub"
        string sort_key "MATCH match_id TEAM team_id"
        string team_id
        string match_id
        string user_sub
        json lineup
        decimal credits_consumed
        decimal expected_points
    }
    MATCH_PAYLOAD {
        string match_id
        string home_team
        string away_team
        string venue
        decimal fantasy_credits
        string source
        json provenance
    }
    POOL_PLAYER {
        string id "operator supplied"
        string name
        string team
        string role
        decimal credits
        boolean is_confirmed_xi
        decimal projected_points
        decimal projected_ownership "nullable"
    }
    MATCHUP_RECORD {
        string batter
        string bowler
        int balls
        int runs
        int dismissals
        int dots
    }
    TOSS_EVIDENCE {
        string winner
        string decision
        string evidence_type "USER_ATTESTED"
    }
    CONFIRMED_XI {
        string_array home "11 IDs"
        string_array away "11 IDs"
        uuid confirmed_by
        string evidence_type "USER_ATTESTED"
    }
    LINEUP_PAYLOAD {
        string match_id
        player_array players "11 validated IDs"
        json captain
        json vice_captain
        string mode
    }
    S3_INTELLIGENCE {
        string object_key PK "intelligence/category/competition/match/user/..."
        string evidence_status
    }
    S3_OPTIMIZATION {
        string object_key PK "optimization/gl/competition/match/user/..."
        json result
    }
```

### S3 warehouse + private research ER

```mermaid
erDiagram
    W_MATCHES ||--o{ W_APPEARANCES : "match_id"
    W_MATCHES ||--o{ W_DELIVERIES : "match_id"
    W_DELIVERIES ||--o{ W_WICKETS : "match + innings + over + delivery_sequence"
    W_APPEARANCES }o--o{ CANONICAL_PLAYER : "player_id / registry identity"
    W_DELIVERIES }o--o{ CANONICAL_PLAYER : "batter_id / bowler_id / non_striker_id"
    MODEL_MANIFEST ||--|| MODEL_ARTIFACT : "validated cohort + archive digest"
    MODEL_MANIFEST ||--|| EVIDENCE_ARTIFACT : "same source binding"
    PRIVATE_WORKSPACE }o--|| ANALYSIS_RECORD : "optional analysis_id"
    ANALYSIS_RECORD ||--o{ TEAM_RECORD : "analysis_id / forecast_id"
    ANALYSIS_RECORD ||--o{ RESULT_RECORD : "optional linked result"
    ANALYSIS_RECORD }o--|| MODEL_ARTIFACT : "model provenance in report"

    W_MATCHES {
        string match_id PK
        string match_date
        string match_type
        string gender
        string event_name
        string venue
        string_array teams
        string toss_winner
        string winner
        string source_digest
    }
    W_APPEARANCES {
        string match_id PK
        string team PK
        string player_id PK "composite logical key"
        string player_name
        string evidence
    }
    W_DELIVERIES {
        string match_id PK
        int innings_number PK
        int over_number PK
        int delivery_sequence PK "composite logical key"
        string batting_team
        boolean super_over
        string batter_id
        string bowler_id
        string non_striker_id
        int total_runs
        boolean legal_delivery
    }
    W_WICKETS {
        string match_id PK
        int innings_number PK
        int over_number PK
        int delivery_sequence PK
        int wicket_sequence PK "composite logical key"
        string kind
        string player_out_id
        string_array fielder_ids
    }
    CANONICAL_PLAYER {
        string player_id PK "Cricsheet registry"
        string player_name
    }
    MODEL_MANIFEST {
        string source_sha256
        string code_revision
        string status
        json model
        json evidence
    }
    MODEL_ARTIFACT {
        string object_key PK
        string gender
        string match_format
        string as_of
        string archive_sha256
        json coefficients_and_metrics
    }
    EVIDENCE_ARTIFACT {
        string object_key PK
        string gender
        string match_format
        string as_of
        string archive_sha256
        json players_and_aliases
    }
    PRIVATE_WORKSPACE {
        uuid owner PK
        string slot PK "private-research/.../workspaces/slot.json"
        json draft
        string analysis_id FK "nullable"
        string etag "optimistic concurrency"
        datetime updated_at
    }
    ANALYSIS_RECORD {
        uuid owner PK
        string record_id PK "32 lowercase hex"
        string kind "analysis"
        string match_id
        string request_sha256
        json request
        json report
        datetime recorded_at
    }
    TEAM_RECORD {
        uuid owner PK
        string record_id PK
        string kind "team"
        string match_id
        string forecast_id FK "analysis record"
        json request_and_report
    }
    RESULT_RECORD {
        uuid owner PK
        string record_id PK
        string kind "result"
        string match_id
        string forecast_id FK "nullable analysis link"
        json report
    }
```

`PK` markers in the S3 sections denote object identity or logical uniqueness—not relational constraints. Athena/Glue supplies the warehouse schema; the full authoritative column definitions live in [`infra/aws/historical-query-catalog.json`](infra/aws/historical-query-catalog.json). Private record writes use immutable object identities; workspace saves use `IfMatch`/`IfNoneMatch` concurrency controls.

### Source-to-owner-to-test wiring ledger

| Capability | Live caller | Implementation | Closest maintained checks |
| --- | --- | --- | --- |
| App registration and fixture isolation | `gl_engine.web_app:app` | `web_app.py`, `universal_engine.py`, `fixture_store.py` | `tests/test_fixture_data_isolation.py`, `tests/test_workspace_api.py` |
| Admin fixture analysis | `POST /api/intelligence/analyze` | `intelligence/api.py` → `pipeline.py` → `ball_simulator.py` | `intelligence_tests/test_direct_execution.py`, `intelligence_tests/test_api.py` |
| Cognito lifecycle and saved teams | `/api/v1/match/*`, `/api/v1/lineup/*` | `match_workflow.py`, `teams.py`, `cognito_auth.py`, `aws_storage.py` | `tests/test_registered_xi.py`, `tests/test_v1_api.py` |
| Local lineup optimization/export | `/api/ortools/optimize`, `/api/export/csv` | `routes/optimization.py`, `ortools_optimizer.py` | `tests/test_optimizer.py`, `tests/test_workspace_api.py` |
| Free public evidence | `/api/v1/free/*` | `api_v1.py`, `free_intake.py`, `free_reports.py` | `tests/test_free_intake_api.py`, `tests/test_free_wbbl_api.py` |
| Cloud historical queries | `/api/history/*` | Historical query Lambda → Athena/Glue/S3 | `intelligence_tests/test_observed_research_mcp.py` |
| Cloud workspace and inference | `/api/model/*` | `research_runtime_handler.py` → shared intelligence modules | `intelligence_tests/test_research_records.py`, `intelligence_tests/test_match_workspace.py` |

## Quick start

### Requirements

- Python **3.10+** (CI tests 3.11 and 3.12)
- Node.js **24** and npm for the current frontend toolchain
- Historical [Cricsheet](https://cricsheet.org/downloads/) archives for training and player evidence
- No AWS account or paid cricket API is needed for the direct local path

### 1. Set up the dugout

```bash
git clone https://github.com/Tashima-Tarsh/DISHA-1.1.git
cd DISHA-1.1
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev,intelligence]"
```

### 2. Prepare and open the workstation

```bash
cd frontend
npm ci
npm run build
cd ..
python internal/runtime/run_server.py
```

Open **http://127.0.0.1:8001**. Set `CRICKET_ADMIN_TOKEN` before using administrative analysis or ingestion endpoints; see [`internal/build/.env.example`](internal/build/.env.example).

For frontend development, run `npm run dev` inside `frontend/`. Vite proxies `/api` to port **8000**, so use `PORT=8000 python internal/runtime/run_server.py` in that setup.

<details>
<summary><strong>Prefer Docker Compose?</strong></summary>

```bash
cp internal/build/.env.example .env
# Set a strong CRICKET_ADMIN_TOKEN in .env before starting.
docker compose up -d --build
curl http://localhost:8844/api/health
curl http://localhost:8844/api/v1/readiness
```

The Compose service exposes the workstation on port **8844** by default. Keep `.env` out of Git and use a persistent volume for local state. See the [deployment guide](docs/DEPLOYMENT.md) for storage and operating boundaries.

</details>

## Train your analyst

We do not judge a player on one highlight reel, and we do not judge a model on random rows. DISHA partitions distinct match dates chronologically: **fit on the past, calibrate on a later period, and test on the future holdout.**

Train the delivery model from a local archive:

```bash
python -m gl_engine.intelligence train \
  --source data/cricsheet/ipl_json.zip \
  --gender male
```

Build the optional identity and opportunity index from the same evidence base:

```bash
python -m gl_engine.intelligence index-evidence \
  --source data/cricsheet/ipl_json.zip \
  --gender male \
  --registry /path/to/people.csv
```

Use `--source` more than once to merge archives. Byte-identical match records are deduplicated; conflicting records are rejected. `--registry` accepts the official Cricsheet `people.csv` and improves identity resolution. Add explicit `--train-end YYYY-MM-DD --calibration-end YYYY-MM-DD` together when you need fixed experiment boundaries.

Artifacts are written to:

```text
var/intelligence/
├── male.json
├── male-evidence.json
└── reports/
```

Use `--directory /your/model/path` or `CRICKET_INTELLIGENCE_DIR` to change that location. Female, ODI, and T10 workflows use their corresponding gender/format arguments and artifact names.

> **Selection rule:** A lower held-out loss against a transparent baseline is useful evidence. It is not automatic promotion, a calibrated match-winner probability, or proof of fantasy contest returns.

## Analyze a confirmed fixture

Once the XIs and batting-first side are genuinely confirmed, hand the analyst a fixture JSON:

```bash
python -m gl_engine.intelligence analyze \
  --fixture /path/to/confirmed-fixture.json \
  --simulations 100 \
  --seed 42
```

The direct fixture contract includes:

| Field | Coaching requirement |
| --- | --- |
| `match_id` | Unique letters, digits, hyphens, or underscores |
| `match_date` | ISO date after the model artifact’s final historical evaluation date |
| `gender`, `format` | `male`/`female`; `T20`/`IT20`, with ODI and T10 artifacts supported by the runtime |
| `source` | Traceable origin of the supplied fixture |
| `xi_confirmed`, `batting_first_confirmed` | Both must be `true` |
| `team_a`, `team_b` | Exactly 11 distinct players per side, in expected batting order; **Team A bats first** |
| Player identities | Cricsheet `id` and `name`; every modeled player needs compatible training coverage |
| `bowling_attack_a`, `bowling_attack_b` | Optional with a historical evidence index; otherwise 5–11 unique IDs from the corresponding XI |

When the evidence index is installed, omitted canonical IDs can be resolved conservatively and workload estimates can be generated from historical batting-entry and bowling records. **These estimates are not confirmation of today’s XI, official batting order, or future overs.** Ambiguous identities, missing history, invalid attacks, and date mismatches fail closed.

Reports are persisted atomically at `var/intelligence/reports/<match_id>.json`.

### Coach’s API clipboard

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/intelligence/models` | Inspect the executable model catalog |
| `GET` | `/api/intelligence/status` | Inspect the installed model inventory |
| `POST` | `/api/intelligence/analyze` | Analyze an explicit fixture with the administrator bearer token |
| `GET` | `/api/intelligence/report/{match_id}` | Retrieve a persisted match report |

## What is—and is not—on the team sheet

**In scope:** historical cricket data ingestion, nine-event delivery probabilities, chronological evaluation, player identity and opportunity evidence, seeded match scenarios, auditable research reports, fantasy scoring and constrained lineup research, a React/FastAPI workstation, and optional AWS research infrastructure.

**Still in the nets:** the delivery simulator omits compound deliveries, fielding, some dismissal types, weather, and pitch effects. Delivery calibration is **not** full-match or fantasy-score calibration. Reference GRU, Transformer, and graph kernels are not production-trained merely because they appear in the catalog. Full-match calibration, production load testing, and independent predictive certification remain unestablished.

**Not promised:** guaranteed winners, Rank 1 probability, profit, ROI, or automatic paid-contest entry. Public observations are source reports, not automatic official authentication. Use the platform as a research assistant, then apply your own cricket judgment.

## Under the hood

| Layer | Technology |
| --- | --- |
| Cricket intelligence | Python, scikit-learn, chronological calibration, NumPy, SciPy |
| Optional research models | LightGBM, CatBoost, PyTorch; additional explainability extras |
| Historical analytics | Cricsheet JSON, DuckDB, Pandas, PyArrow |
| Optimization | Google OR-Tools CP-SAT |
| Backend | FastAPI, Pydantic, Uvicorn |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, Three.js |
| Optional operations | Docker, AWS Lambda/S3, n8n, MCP research tools |

## Repository tour

| Path | Purpose |
| --- | --- |
| [`gl_engine/`](gl_engine/) | FastAPI application, simulation, intelligence, providers, and evidence services |
| [`gl_engine/intelligence/`](gl_engine/intelligence/) | Delivery models, evidence indexing, simulation, evaluation, and research workflows |
| [`frontend/`](frontend/) | Public React and TypeScript cricket operations workspace |
| [`internal/`](internal/) | Runtime entrypoints, build metadata, engineering instructions, and configuration |
| [`data/cricsheet/`](data/cricsheet/) | Historical ball-by-ball source archives |
| [`training/`](training/) · [`scripts/`](scripts/) | Model training, evaluation, ingestion, and matchday execution tools |
| [`tests/`](tests/) · [`intelligence_tests/`](intelligence_tests/) | Maintained regression and integration tests |
| [`infra/aws/`](infra/aws/) | Lambda, API Gateway, CloudFront, and build definitions |
| [`n8n/`](n8n/) · [`browser/`](browser/) | Optional workflows and browser evidence intake |
| [`docs/`](docs/) | Current architecture, operations, and research documentation |
| [`internal/config/model_registry.json`](internal/config/model_registry.json) | Versioned model artifact bindings |
| [`edgeforge/`](edgeforge/) | Maintained compatibility interfaces |

Generated simulations, local credentials, browser sessions, and machine-specific worktrees are not repository content. Immutable research evidence belongs in the configured AWS evidence store.

## Run the drills

```bash
python -m pytest tests intelligence_tests -q

cd frontend
npx tsc -b
npm run lint
npm run build
```

Tests use controlled inputs to verify behavior; they never substitute for confirmed match evidence or establish predictive skill. Chronological model fitting, source checksums, cohort identity resolution, and independent evaluation are required before promotion. Record failures as well as wins, and do not treat historical scorecards or synthetic test inputs as official contest observations. See the [validation notes](docs/MODEL_VALIDATION.md) and [research protocol](docs/research/protocol.md).

## Keep reading

- [Platform architecture and match lifecycle](docs/ARCHITECTURE.md)
- [Intelligence runtime and model registry](docs/INTELLIGENCE_REFERENCE_RUNTIME.md)
- [Out-of-time validation and uncertainty](docs/MODEL_VALIDATION.md)
- [Grand League optimizer mathematics](docs/GRAND_LEAGUE_OPTIMIZER.md)
- [Grand League rank objectives and scenario evidence](docs/GRAND_LEAGUE_RANK_OBJECTIVES.md)
- [Fantasy scoring rules](docs/SCORING_RULES.md)
- [Deployment and operations](docs/DEPLOYMENT.md)
- [Security boundaries](docs/SECURITY.md)
- [Research evidence and limitations](docs/research/README.md)
- [Research protocol](docs/research/protocol.md)
- [Cricsheet terms and attribution](https://cricsheet.org/terms/)

## Make the repository discoverable

A useful README earns attention; repository metadata helps cricket developers find it. In the GitHub repository’s **About** section, use a concise description such as **“AI cricket coach for ball-by-ball prediction, IPL analytics, match simulation, and fantasy cricket research.”** Add topics including `cricket`, `cricket-analytics`, `ipl`, `t20`, `fantasy-cricket`, `dream11`, `sports-analytics`, `machine-learning`, `fastapi`, and `react`.

For stronger discovery, add a real dashboard screenshot or short demo GIF, publish meaningful release notes, and link detailed examples from the project wiki. README wording alone cannot guarantee GitHub search rank; useful examples, accurate topics, community engagement, and reproducible results matter more.

## Data, license, and fair play

Historical ball-by-ball records come from **[Cricsheet](https://cricsheet.org/)** and remain subject to its **ODC-By 1.0** terms. Preserve source attribution and the original records. Public references are discovery aids; two agreeing submitted reports are explicitly unattested rather than independently authenticated. Do not scrape without authorization or upload fabricated observations.

The project source is available under the **[MIT License](LICENSE)**. Third-party code and datasets retain their own terms; review the [documentation index](docs/README.md) and [Cricsheet terms](https://cricsheet.org/terms/) before redistribution.

If this project improves your preparation, **star the repository and share a reproducible experiment—not just a winning screenshot.** The best contribution is a clearly bounded question, evidence another coach can inspect, and an honest account of where the plan did not work.

> **Final team talk:** Respect the conditions. Trust the long innings, not one lucky over. Keep the evidence, show the uncertainty, and only then walk out to bat.
