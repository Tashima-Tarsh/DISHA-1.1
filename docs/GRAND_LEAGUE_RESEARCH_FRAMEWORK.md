# Universal Grand League research contract — v1.1

Applies to DISHA-1.1 across BBL, IPL, ILT20, SA20, PSL, CPL, BPL, LPL, international T20, T10, ODI and other supported formats. This is a research and engineering contract, not predictive certification or a winning guarantee.

## Match-specific input contract
- Freeze provider match ID, competition, date, forecast cutoff, canonical player identities, toss, venue, announced participant/replacement roles, and provenance.
- Distinguish fantasy platform role from actual batting position, bowling allotment and fielding opportunity. Use listed order when supplied; otherwise allow labeled XI-balance structural inference (`INFERRED_FROM_XI_BALANCE`) alongside explicit uncertainty.
- Apply the format-specific innings, powerplays, substitutions and scoring rules. Use the dated platform scoring profile; caller-attested equivalence must be identified.
- Collect platform credits, pick ownership, C and VC ownership separately, dated/source-attributed. Missing values are not zero. Because platforms round percentages and omit sub-threshold picks, accept snapshots within practical tolerance (`1085%–1115%` player sum, `97%–103%` C/VC sum) and record any residual explicitly.
- Use explicit contest rules: role min/max, side limit, budget, eligibility, multipliers and optional exact credit targets. No universal maximum of four all-rounders, fixed team ratio, or mandatory 82.5/83.5-credit target. The Stars-Strikers post-match screenshot revealed a five-AR lineup excluded by an assumed four-AR rule. This is a feasibility defect, not proof the corrected model would have selected the winner.
- Do not assume any platform rule from a historical winner; obtain current evidence. Legacy replay policies remain diagnostic only.

## Cricket model
- Joint ball-by-ball trajectories conditioned on format, venue, opponent, role, batting order, wickets, innings target, phase, and bounded bowling workload. Separate `OBSERVED`, `INFERRED_FROM_XI_BALANCE`, and `MODELLED` signals.
- Hierarchical shrinkage and temporal weighting for small matchup samples/cold starts and smaller cohorts (e.g., `female_ODI`, `ILT20`). Record denominator, format, date and source. Influencer assertions are qualitative until reconciled with timestamp-valid delivery records; do not insert unsupported pseudo-observations.
- Model fielding and replacement eligibility; preserve match outcome correlations. Weather only if learned and validated; otherwise label unmapped.
- Evaluate distributions with proper scoring rules and rolling chronological walk-forward validation: delivery log loss/Brier, team score error, player fantasy calibration, joint outcomes, uncertainty and baseline comparisons.

## Contest research
- Base, differential, hidden gem, and trump labels are descriptive; none is a mandatory quota or a proxy for quality.
- Hidden Gem reporting is opt-in and requires a fully eligible 22-player pool with source-attested roles and scenario scores. Low ownership alone is insufficient. Score-rank shares split first-place ties and include ties for top-three/top-11 membership; these are not legal winning-XI inclusion frequencies or contest-rank probabilities.
- Player leverage is the supplied scenario block's top-11 scoring share minus supplied player ownership. Hidden C/VC rankings use their separate observed ownership; null values never become zero and exclude the player from that affected ranking. Thresholds are research hypotheses, not validated winning formulas.
- Candidate roles such as opener promotion, death bowling or part-time bowling may come from source-attested tactical inputs OR labeled XI-balance structural inference (`INFERRED_FROM_XI_BALANCE`, e.g., fewer than 5 frontline bowlers in a confirmed XI). Never infer tactical roles from low ownership alone.
- Explicit joint candidate enumeration/optimization under legal inputs. Separate proposal, selection and audit samples; no claim of global empirical optimum from bounded shortlists. Hidden Gem/C/VC diagnostics on a chosen lineup use only the held-out audit scenarios.
- Compare fixed-credit policies to unrestricted legal budgets without hindsight. Assess C/VC separately and preserve correlations.
- Synthetic contest fields must be tagged synthetic, disclose ownership reconciliation and fit error, uncertainty, ties, duplication and assumptions. Because full 100% opponent rosters are unavailable from platforms, calibrate duplication and rank models against observed winning scores, top-K leaderboard tiers, and marginal ownership models.
- Freeze predictions before lock. Compare with random legal, conventional and expert baselines on genuinely untouched matches. Post-match observations are development evidence, not independent confirmation. No profit or Rank 1 guarantee.

## Acceptance and release gates
1. Unit and integration tests for dynamic contest rules (including five AR where explicitly permitted), invalid rules and ledger integrity.
2. Independently reproduce pre-match input provenance, joint simulated scores and output constraints.
3. Report field-completeness diagnostic and null rank probability when calibration evidence is missing.
4. Research promotion requires independent validation and documented uncertainty, not CI or simulation count alone.
5. Separate research, tested, merged, deployed and scientifically qualified statuses. Engineering releases and model promotions have independent acceptance criteria; missing scientific qualification alone does not block engineering fixes.
6. No fixed 80-match prerequisite. Evaluate BBL, IPL, ILT20, ODI and other cohorts using rolling walk-forward validation and hierarchical shrinkage where cohorts are small, reporting sample size, coverage, and uncertainty. Preserve previous artifacts and append new evaluations, rather than overwriting history.
7. Freeze forecasts and baseline before lock; as completed matches arrive, deduplicate by canonical match ID and compare published fantasy scores where available, otherwise label reconstructed points and observed scorecard metrics separately. Report delivery log loss/Brier, team and player error, interval coverage, exclusions, and evidence IDs by competition, format and gender. Do not tune against or repeatedly open a sealed confirmation set; any new model selection requires a new frozen protocol.

## Research references
- Hunter, Vielma, Zaman, Picking Winners in Daily Fantasy Sports Using Integer Programming: https://arxiv.org/abs/1604.01455
- Haugh, Singal, How to Play Fantasy Sports Strategically (and Win): https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3393127
- Davis, Perera, Swartz, A Simulator for Twenty20 Cricket: https://doi.org/10.1111/anzs.12109
- Davis, Perera, Swartz, Player evaluation in Twenty20 cricket: https://doi.org/10.3233/JSA-150002
- Gneiting, Raftery, Strictly Proper Scoring Rules, Prediction, and Estimation: https://stat.uw.edu/research/tech-reports/strictly-proper-scoring-rules-prediction-and-estimation-revised
