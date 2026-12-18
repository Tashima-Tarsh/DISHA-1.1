# DISHA-1.1 engineering completion ledger — 2026-12-17

## Verified merged and deployed engineering work

- PR #162: frozen ILT20/ODI phase evaluation. Merge
  `4b02193455b8b560d9aa548fbd4f6c801cfbdf2c`.
- PR #163: canonical player identity resolution. Merge
  `2eab4006fac8aec4fe34d031e54a027959c0b657`.
- AWS runtime: Lambda version 17, exact merged revision `2eab400...`.
- Universal endpoint: `POST /app/matchday`.
- Successful research response: match `bbl-source-listed-897763-research-20261217`,
  4 simulations, seed 42, 8 audited innings, HTTP 200, `RESEARCH_UNCALIBRATED`.
- Persistence readback verified for record `5c8c8d9a7a5d4b1ca9af73bec736de63`.
- Full regression suite completed without failures.

## Defects reproduced and fixed

1. Log-loss confidence interval sign error in the new phase evaluator.
2. Free-hit state propagation at over boundaries in replay/evaluation paths.
3. Canonical IDs rejected when absent from aliases despite evidence registry membership.
4. Incorrect ILT20/ODI model/evidence binding during smoke reconstruction.
5. Frozen categorical feature mapping incompatible with DictVectorizer.
6. Missing sample-output contract in the smoke harness.
7. Development-contaminated 42-match record incorrectly treated as untouched.
8. Docker Hub authorization failures blocking base-image pulls in CI.
9. Accidental full training from a readiness invocation; bounded dependency check added.
10. Fake missing ownership/default demo behavior and disconnected response claims.
11. Universal matchday deployment lagged merged source.
12. Research-state insertion regression corrected and protected by a test.

## Remaining scientific and evidence blockers

1. 80 genuinely untouched BBL confirmation matches with match-ID disjointness,
   point-in-time availability and paired log-loss/Brier gates.
2. Full-match calibration and independently verified fantasy roles/credits/points.
3. Exact PR161 smoke workload bindings were not preserved; original medians are
   not independently reproduced.
4. Venue/matchup effects require held-out measurement before numerical application.
5. Independent scientific approval for promotion is not obtained.
6. Interactive browser Cognito acceptance is not verified without authorized
   browser credentials/automation.

No model promotion, scientific certification, guaranteed Rank 1 or contest edge
is claimed. Production remains a research service.
