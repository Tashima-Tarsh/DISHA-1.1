# Books → Ball-by-Ball Rating → GL Team Making → Trump C/VC: Gap Analysis

Date: 2026-12-22. Sources verified via Open Library (titles/authors/years real;
principles paraphrased, no fabricated quotes).

## The complete chain (what “trick” literature actually prescribes)
1. **Rate players ball-by-ball** — base rates by phase/matchup/venue, shrunk
   for small samples (Wigmore & Wilde, *Cricket 2.0*, 2019; Silver, *The
   Signal and the Noise*, 2012).
2. **Simulate jointly, not player-by-player** — correlations/stacks decide
   tournament outcomes (Brown, *Sports Betting and Fantasy Sports*, 2022).
3. **Price vs ownership** — buy ceilings the market underprices (Lewis,
   *Moneyball*, 2003; Miller & Davidow, *The Logic of Sports Betting*).
4. **Pick C/VC by joint ceiling** — the 2x/1.5x pair that booms *together*,
   weighted against captain/vice ownership (Brown GPP theory).
5. **Calibrate** on held-out data before trusting any of it (Silver).
6. **Size entries** by bankroll/variance, review process not outcomes
   (Duke 2018; Mauboussin 2012).

## What was already in code vs what was missing
| Step | Books | Code before this PR | Gap |
|---|---|---|---|
| 1 rating | phase/venue/matchup base rates | delivery model + lifecycle fits scattered | **No single auditable composite rating** → `player_rating.py` (this PR) |
| 2 joint sim | correlated stacks | simulator + joint_statistics (triples, tail lift) | none |
| 3 pricing | mispricing vs ownership | gl_tail / bbl_gl_joint ownership marginals | none structural |
| 4 trump C/VC | joint-ceiling pair / ownership | trump_scores per-player only (R198/R228-230) | **No ordered-pair joint ranking** → `trump_cvc.py` (this PR) |
| 5 calibrate | held-out coverage | delivered this session (`p90_calibration`, MISCALIBRATED finding) | trained-model rerun still required |
| 6 sizing | Kelly/variance | delivered this session (`entry_sizing`) | none |

## Hidden-trick verdict
There is no secret algorithm. The books converge: (a) joint ceilings beat
alone averages, (b) correlated stacks + anti-correlation caps, (c) trump =
top-decile ceiling with below-median ownership, C/VC by joint boom, (d) all
of it worthless uncalibrated. Items (a)–(c) now have direct code:
`player_rating` → simulator samples → `bbl_gl_joint`/`gl_tail` XI →
`trump_cvc` ranked pairs, gated by `p90_calibration` + `entry_sizing`.

## Still missing (honest list)
- Trained-model P90 calibration pass (only fixed-prior measured so far)
- Observed (not modelled) ownership snapshots for live trump ranking
- Handedness effects (no labels in any source fetched; plumbing only)
- Learned-optimal rating weights (composite weights are configurable defaults)
