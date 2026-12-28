# Offline Grand League experiment

Run from the repository root with the AWS and intelligence dependencies installed.

```sh
python -m gl_engine.intelligence.contest_experiment --request request.json --model model.json --output new-report.json
python -m pytest -q tests/test_field_portfolio.py
```

Supply a dated DISHA T20 delivery model. The command refuses to overwrite an output. Keep the original inputs with the output and verify both SHA-256 values before replaying. No login, payment, entry submission or live forecast registration occurs.

## Request

Use a JSON object containing the following fields.

| Key | Value |
| --- | --- |
| match_id, date, gender, venue, source, platform | Fixture ID, ISO date, model cohort, exact ground name, input provenance and HERO11 or Dream11 |
| pool | Exactly 22 records in batting order within each side. Side A bats first. Each record contains id, name, side, role, credits, ownership, captain_ownership, vice_ownership, eligible and source. Use registered IDs, A or B, WK/BAT/AR/BOWL, eligible true and percentages on a 0–100 scale. |
| attacks | Object with A and B arrays of 5–11 unique bowling IDs belonging to each respective side |
| rules | source, credit_budget, max_per_side, role_limits with [min,max] for all four roles, captain_multiplier 2, vice_multiplier 1.5 |
| seed, simulations | Cricket seed and 24–10000 full matches. Start small. |
| field | spots including own entries, independent field seed, allow_missing_ownership. Missing C/VC weights use a neutral default or the dated Hero11 model. Selection percentages remain required. |
| portfolio | size 1–20 and max_overlap 0–10. Use feasible settings for the shortlist. |
| shortlist | Optional number of ordered entries retained per credit group, 1–400 plus up to that many joint scenario candidates overall |
| opportunities | Optional A/B batting_logits (11 by 11) and bowling_weights aligned to attack order, as consumed by simulate_match_samples |
| allow_population_prior, resolved_ids | Explicit opt-in only for IDs independently resolved in the player registry. Supply all 22 IDs. Missing fitted players use phase population rates. |
| venue_history | Optional sensitivity check. Supply venue, through (prior ISO date), source and runs (array of earlier full-length first innings at that ground). |

## Interpretation

The solver screens legal XIs and captain pairs by a joint score proxy, chooses on a second block and reports outcomes on a third. Two independently drawn synthetic opponent fields share input ownership weights. Each portfolio reserves its own seats. Greedy selection maximizes union coverage of top-ten events under an overlap cap. The best score shared by multiple portfolio entries counts as a tie. A tie at tenth counts as top ten.

Venue sensitivity reweights selection and evaluation separately using historical shares at 170 or less, 171–200 and 201 or more. Proposal screening stays unchanged. Compare with a run omitting venue_history and keeping seeds fixed. Inspect effective_audit_size before interpreting weighted frequencies. No support for a required band stops the run.

Only the caller supplies XIs and batting order. This tool cannot attest to the toss or team sheets. The model may lack venue, player, style or matchup coverage. Generated lineups use conditional selection odds and within-XI captain weights. This does not learn all correlations or reproduce exact marginal shares. Check ownership_mass_audit. Simulated frequencies do not establish real-world rank probabilities. Keep reports outside verified forecast and calibration stores.

### Live BBL matchday

Send the explicit contest rules and the current contest entry count, including your own seats. Use a separate request for each field size. The general lineup route uses the same contest_simulation object. For example, a contest with 50,000 entries can use the following fields alongside the fixture and player pool.

```json
{"objective":"top_10","allow_missing_ownership":true,"contest_simulation":{"spots":50000,"seed":41,"hero11_match_date":"2026-12-29"}}
```

Use the actual fixture date. The optional Hero11 model requires a date after 28 December 2026. It uses locked pick-share bands from 17 matches for missing captain choices and conditions vice-captain choices on the captain band. Supplied percentages take precedence. The duplicate share estimate uses modeled captain shares. It extrapolates outside the historical field-size range. The standalone player ownership estimator remains rule-based.

Screening uses a contest-size and target dependent normal quantile alongside high-scoring combinations from individual proposal draws. Separate draws select and audit teams. Rank validation separates contests by platform, evidence mode and order of magnitude of field size. It needs timed forecasts matched to actual results.

The daily BBL intake workflow archives Cricsheet and an inventory as GitHub artifacts. Review the overlap with the December 28 Cricbuzz record before updating delivery counts. It does not retrieve private contest data or change the production model.
