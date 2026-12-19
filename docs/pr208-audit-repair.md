# PR #205 audit follow-up (base PR #208)

## Retired reference code

The unused ILT20 scenario simulator, cascading opportunities and integrated
pipeline contained demonstration-specific teams, fallbacks and synthetic
outputs. Their import paths now fail closed rather than emitting stale forecasts.
The supported entry points are the evidence-bound matchday runtime and BBL
matchday runtime. Standalone hardcoded demonstrations in the legacy optimizer,
browser injector and live tracker are removed. Historical Git objects remain.

Historical `data/research/dc_vs_sw/` reference inputs/outputs are preserved
as evidence, not as live squads or certification evidence. In particular the
earlier declared 83/84-credit lineups require independent arithmetic and
platform-rule verification; retrospective reconstructions, incomplete segments,
and unsupported validation assertions must not be promoted into production data.
Do not use that directory to populate a new fixture.

## Severity / engineering changes

- High: bounded synthetic field reports actual sampled entries, not advertised
  contest capacity; requested capacity remains separate. Missing C/VC evidence
  or legal opponents suppresses field metrics. No fabricated duplicate projection.
- High: confirmed pool governs both candidate and opponent players; conflicting
  locks/C/VC fail validation. Candidate exclusions do not alter opponent pools.
- High: saved BBL joint requests validate pool identity/side/role against the
  saved analysis and honor explicitly sourced credit/multiplier rules.
- High: supplied rank evidence must match a caller-declared entry count before
  exposing the top-level rank probability. A matched count is not independent
  proof of complete field. The conditional estimate remains a sample diagnostic.
  Mutually exclusive sole-first and tied-first calibration probabilities must
  sum to at most one.
- High: diagnostic artifact cache is scoped by validation kind.
- Medium: report correct simulation engine, shared random draws across candidate
  teams, role/side constraints, zero ownership handling and C/VC availability;
  distinguish retired-not-out and non-bowler wickets.
- Medium: no claimed weather effect or arbitrary scenario probabilities where
  those measurements are unavailable; anonymous readiness is not authenticated.

## Remaining qualification gates (not code-complete)

Historical complete contest entries and ownership, independent BBL confirmation,
full-match/point calibration, weather effects and official fantasy scoring
validation remain evidence-dependent. The legacy synthetic field is capped at
1,200 opponents; it does not attempt or claim enumeration of all contest spots.
The change does not establish production or Rank-1 certification.

- High: CloudFront GET route contract now admits authenticated diagnostics and provider requests without exposing them to anonymous callers. Edge health reports only what the edge can verify, not a hardcoded backend revision. The cloud workspace uses the existing managed-auth flow and preserves refresh tokens when a refresh response does not rotate them.

- High: legacy joint optimizer no longer manufactures opponent score distributions from a candidate’s own distribution or assigns probability floors/caps. It ranks candidate score tails and returns null contest metrics; respects caller credit cap and rejects incomplete scenario scores. Wicket summaries count wickets rather than deliveries.

- High: ILT20 reference preparation no longer fabricates a pre-match frozen timestamp or verified rules; emits a separate retrospective-only schema and retains the raw reference data with a quarantine notice.

- High: legacy player pool registration and universal adapter now carry separately supplied C/VC percentages, validate their range and distinguish absent evidence from a genuine zero.
