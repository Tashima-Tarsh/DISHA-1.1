# Universal matchday experimental quality gate

The generic T20/ODI path remains research-only. The authenticated POST /app/matchday route requires a confirmed caller-attested fixture with named XIs and sourced roles, explicit competition, research_only=true, and 2-50 simulations. The larger AWS batch CLI remains separate. BBL's dedicated route is unchanged.

Experimental phase adjustment is opt-in and limited to men's ILT20 and pooled men's ODI, bound to the exact evaluated model hash and verified diagnostic hash. It must not be combined with population fallback. Independent model validation remains outstanding.

Experimental competition context is opt-in. It requires a pinned SHA-256, correct gender/format/competition, and point-in-time cutoff. It supplies descriptive venue evidence and shrinks historical batting positions and bowling workload toward pooled estimates with ten prior innings. Pair counts are stored but not used as delivery-probability coefficients. No weather effects are learned.

API configuration (not deployed by this PR): UNIVERSAL_PHASE_BUCKET, UNIVERSAL_PHASE_KEY, UNIVERSAL_CONTEXT_BUCKET, UNIVERSAL_ILT20_CONTEXT_KEY, UNIVERSAL_ILT20_CONTEXT_SHA256, UNIVERSAL_ODI_CONTEXT_KEY, UNIVERSAL_ODI_CONTEXT_SHA256. Route rejects unconfigured experimental artifacts.

AWS evidence 2026-12-17:
- Phase diagnostic: s3://disha11-cricket-data-prod/gl_research/quality_audits/20261217-universal-phase-diagnostic.json, SHA256 75f7cfaf7def528e503ecb97a1a39faacf682ffbb1243c5896b3396a8dba066b. Development overlap; not independent.
- ILT20 context: s3://disha11-cricket-data-prod/gl_research/competition-context/20261217/ILT20-5699895fba30badd.json, SHA256 5699895fba30badd19bbf209146039477a545f7863ab8205118bc9b0df65242c (159 matches, 3 venues).
- ODI context: s3://disha11-cricket-data-prod/gl_research/competition-context/20261217/ODI-d660008ae99a008f.json, SHA256 d660008ae99a008feddbd85865cf39c2c7de198aeed7214da368cf64850ec8c1 (2416 matches, 190 venues).
- SSM 4cb86c3d-a1b8-4b8c-8d8f-c3f6e3074093: paired archived-roster smoke; first innings medians 279 -> 174 T20 and 485 -> 292.5 ODI, 32 trajectories per model, audited ledgers. Not actual forecasts or validation. Artificial fixture date after model cutoff; archived input roles inferred solely for smoke.
- SSM cd62909b-12ae-4e34-ae58-b5ddea0c8399: 16 trajectories each with automatic historical attack selection and point-in-time context; medians 175 and 268.5, 32 audited innings per format; hash/cutoff rejection passed.

Remaining: independent full-match calibration, true fixture roles and platform scoring, exact competition rule support (including replacement players), weather, production packaging/IAM/route verification, and contest-level validation. No calibrated rank or uniqueness estimate.


## Shared joint analytics contract

The generic T20/IT20/ODI path and the BBL joint research path now share the
same joint scenario engine. The dedicated BBL route retains its previous
82.5/83.5 exact-credit policy. For a **new** generic matchday record:

1. POST `/app/matchday` with `research_only: true`, explicit competition,
   24–50 simulations, a caller-attested batting-first XI on each side, and
   sourced roles. This stores the aligned samples and audited innings.
2. POST `/app/lineup` with `mode: "GL_JOINT"`, `analysis_id`, `pool` and
   `rules`. No `ownership_weight` field is accepted in this mode. Each of
   the 22 participant records must provide canonical id, name, side, role,
   credits, eligible, ownership, captain_ownership, vice_ownership and source.
   The roster IDs, roles and sides must match the saved analysis.
3. Rules supply source, credit_budget, role_limits, max_per_side,
   captain_multiplier (2), vice_multiplier (1.5), and either exact_credit_targets
   (1–20 values) or min_credits/max_credits within the budget. With neither
   credit field, only the explicitly supplied total budget applies.
   Separate maximum captain/vice ownership constraints are optional.
4. The offline AWS batch CLI accepts `--competition` and `--contest` pointing
   to a JSON object with pool and rules. It invokes the same engine on the
   **complete** ledger-audited batch matrix, not a single batch.
5. The frontend fixture workflow calls the saved-record joint path with
   explicit competition, roles, ownership and rules. The older additive
   GL/SL API contract is retained for backward compatibility.

The joint score profiles expose audit-block P10/P50/P90/P95 and the
tie-adjusted fraction of scenarios in which each player scores highest,
along with supplied XI/C/VC ownership and credits. These are descriptive
inputs for base, overlooked and high-impact player assessment, **not**
validated player classes or historical winner probabilities. The existing
heuristic shortlist/leverage objective is not a globally optimal empirical
tail or calibrated contest model. No contest data is invented.

This contract is for exactly 22 participants in generic T20/ODI; the
dedicated BBL path handles its existing designated-player rules. IPL
Impact Player substitutions, learned weather effects, numerical venue and
matchup calibration outside evaluated paths, independent fantasy-point
calibration, historical ownership/contest entries and calibrated ranking
remain evidence/implementation gaps. Source-level integration is distinct
from verified production deployment.
