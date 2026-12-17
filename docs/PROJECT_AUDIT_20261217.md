# Project audit and correction ledger — 2026-12-17

## Scope

Full project audit using Ponytail, DISHA architecture/backend/data-quality/
numerical-computing/testing skills and independent scientific verification.
Current correction PR: #170. Production research service remains research-only;
no scientific or fantasy certification is implied.

## Fixed defects

1. Observed chase/defence winner labels were reversed.
2. Super-over deciders were treated as ties; declared super-over winner is now
   preserved while ordinary tied/bowl-out cases remain tied.
3. BBL batting aggregates counted no-balls as legal bowling deliveries instead
   of separating legal bowling deliveries from batter balls faced.
4. Retired-out was omitted from innings wickets; retired-not-out was counted
   incorrectly. Both are now consistent with dismissal/bowler-credit semantics.
5. Full-match research accepted missing model/evidence/calibration chronology.
   Model/evidence/calibration cutoffs are now enforced.
6. Population fallback could use post-cutoff evidence or bypass T20-only scope;
   fallback is now conditional and prior-date checked.
7. Calibration could reintroduce wicket probability on a free hit; incumbent
   free-hit distribution is now preserved.
8. Saved-team reads were unauthenticated and storage corruption looked like an
   empty store. Admin auth and explicit unavailable-store errors are enforced.
9. Analyst responses fabricated venue soil/dew/chase fields, claimed a connected
   database when missing, and returned zero-ball head-to-head evidence. These
   paths now return explicit unavailable evidence.
10. Retained full-match validator referenced deleted APIs and could crash before
    its first simulation. It now uses current opportunity/cold-start interfaces,
    numeric bowling weights and chronology checks.

## Verification

- Full regression suite completed without failures after all corrections.
- Frontend build and lint passed.
- Independent reviews identified additional defects; those were corrected and
  covered by regression tests.
- PR #170 merged as `3d65fc61d7cd04d410fa5d3d2581de1616db303f`.
- AWS runtime/frontend builds succeeded. Lambda version 19 deployed.
- Public health serves `3d65fc61d7cd04d410fa5d3d2581de1616db303f`.
- Readiness HTTP 200 with all four evaluated model cohorts available and
  `qualified_production_model=false`.

## Remaining work

- Scientific independent confirmation and full-match/fantasy calibration remain
  incomplete; this deployment does not promote a model.
- Frontend provider contract alignment and interactive Cognito browser acceptance
  remain separate engineering tasks.
- Historical weather/venue effects require held-out validation before numerical
  application.
- Large simulation optimization was measured separately; do not extrapolate the
  small context-ratio cache improvement to all competitions or models.
