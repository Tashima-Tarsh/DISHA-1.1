# BBL unified matchday research backend

`POST /app/bbl/matchday` on the existing authenticated model runtime. Existing `/bbl/forecast` stays unchanged.

## Request

- `fixture`: match_id, match_date (ISO date), exact archived venue key, source of XI/toss, batting_first (A or B), scoring_source, scoring_rule_version (`dream11_published_2026_12_03`), appearance_ids, teams.
- `teams.A` and `teams.B`: batting_xi (11 canonical Cricsheet IDs), designated_batter and designated_fielder (both null or paired), keeper, bowling_candidates (5-11 IDs from fielding XI excluding keeper). Designated batter cannot field or bowl. Designated fielder cannot bat. Source and participant eligibility remain caller-attested.
- `pool`: one row per participant (22-24), with id, name, side, role (WK/BAT/AR/BOWL), credits, ownership, captain_ownership, vice_ownership, eligible, source. Ownership values are percentages (0-100) or explicit null for unavailable data. Roles and appearance bonuses must be sourced; the profile is Dream11 research scoring and must not be passed off as a different platform's verified scoring.
- `rules` (optional): source, credit_budget, exact_credit_targets (82.5 and/or 83.5), role_limits (all four role min/max pairs), max_per_side (6 or 7), optional max_captain_ownership and max_vice_ownership.
- `simulations`: 24-64 on Lambda. `seed`: unsigned 32-bit integer. `research_only`: true. `save`: optional boolean for private record storage.
- `allow_missing_ownership`: default false. True is diagnostic only; missing ownership contributes no leverage. Never mark an incomplete ownership result as a final GL lineup.
- `weather` (optional): source, observed_at (ISO timezone-aware timestamp), temperature_c, relative_humidity_pct, wind_kmh, precipitation_mm. Recorded but not numerically applied without learned, historically aligned coefficients.

Use official competition rules, actual platform evidence and exact fixture cutoff. No future results. The archive context currently has latest availability 2026-01-26 and fitting cutoff 2026-12-17; it must not be used for earlier fixtures. Update and revalidate context when genuinely newer data becomes available.

## AWS batch

```bash
python -m scripts.run_bbl_matchday --prior prior.json.gz --context context.json.gz --request request.json --output output --batch-size 512
```

Request supports up to 300000 trajectories. Batch seeds derive from SeedSequence. The runner saves compressed aligned joint samples and a report with SHA-256; do not imply a large run was completed merely because support exists. All innings are independently ledger-checked. Lambda stays bounded. Context is pinned to a SHA-256 and uses a nine-event research simulator; no over-rate clock, compound extras or non-credited dismissal model. The historical weather alignment is absent. Role-sensitive point adjustment and joint upper-tail estimates remain exploratory. The solver screens all feasible XIs and ordered C/VC assignments via a normal-tail proxy; the shortlist is evaluated on a separate scenario block and reported on a third block. This is not an exact empirical-tail global optimum, actual contest rank probability, or scientific certification.

## Evidence

Context: `s3://disha11-cricket-data-prod/gl_research/bbl/matchday-context/v1/context.json.gz` (615 prior matches, 496 scorecard-replay matches, 539 surge windows, 24 venues, 13517 phase/free-hit pair keys).

AWS smoke: 23 participants, 64 trajectories, 128 audited innings. Retained 4096-trajectory artifact: 19559 exact-credit XIs, 2151490 ordered pairs, 400 shortlisted, 23 unavailable VC ownership entries; strict mode blocks, diagnostic mode verifies constraints. This is a development-only verification, not independent evidence or a new live match prediction.

`s3://disha11-cricket-data-prod/gl_research/bbl/unified-verification/v1/`
