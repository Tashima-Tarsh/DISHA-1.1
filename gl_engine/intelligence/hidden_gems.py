"""Evidence-gated Phase 18 Hidden Gem, Differential, and C/VC intelligence.

Candidates are ranked by scenario outcomes relative to supplied ownership, not by
low ownership alone. Frequencies describe the supplied finite scenario block;
they are not calibrated future probabilities, real contest ranks or guarantees.
"""
import math

import numpy as np

GL_COMBINATION_STRATEGIES = (
    {"name": "Balanced GL", "core": 7, "differential": 3, "hidden_gems": 1, "validated": False},
    {"name": "Aggressive GL", "core": 6, "differential": 3, "hidden_gems": 2, "validated": False},
    {"name": "Contrarian GL", "core": 5, "differential": 3, "hidden_gems": 3, "validated": False},
    {"name": "Extreme differential", "core": 4, "differential": 4, "hidden_gems": 3, "validated": False},
    {"name": "Scenario-specific", "core": "dynamic", "differential": "dynamic", "hidden_gems": "dynamic", "validated": False},
)

HIDDEN_GEM_ARCHETYPES = (
    ("unexpected_opener", "Unexpected opener", "batting_promotion_prob", 0.25),
    ("hidden_death_bowler", "Hidden death bowler", "death_overs_expected", 1.0),
    ("powerplay_destroyer", "Powerplay destroyer", "powerplay_matchup_edge", 0.05),
    ("underrated_spinner", "Underrated spinner", "pitch_spin_edge", 0.05),
    ("silent_all_rounder", "Silent all-rounder", "all_rounder_opportunity", 0.25),
    ("collapse_beneficiary", "Collapse beneficiary", "middle_order_rescue_prob", 0.20),
    ("forgotten_performer", "Forgotten performer", "recent_form_dip_with_role", True),
    ("matchup_specialist", "Matchup specialist", "matchup_edge", 0.05),
    ("venue_specialist", "Venue specialist", "venue_edge", 0.05),
    ("hidden_wicketkeeper", "Hidden wicketkeeper", "wicketkeeper_upside", 0.15),
    ("part_time_bowling_trump", "Part-time bowling trump", "part_time_overs_expected", 0.5),
    ("unpopular_finisher", "Unpopular finisher", "death_batting_sr_edge", 0.05),
    ("replacement_player", "Replacement player", "replacement_role_expansion", True),
)


def _check(player_ids, samples, rows, *, minimum_samples):
    ids = list(player_ids)
    x = np.asarray(samples, dtype=float)
    if type(minimum_samples) is not int or minimum_samples < 2:
        raise ValueError("Minimum scenario count must be an integer of at least two")
    if len(ids) != 22 or len(set(ids)) != 22 or x.ndim != 2 or x.shape != (len(x), 22) or len(x) < minimum_samples or not np.isfinite(x).all():
        raise ValueError(f"Require at least {minimum_samples} aligned, finite 22-player scenarios")
    if not isinstance(rows, list) or len(rows) != 22:
        raise ValueError("Exact 22-player evidence pool required")
    by = {row.get("id"): row for row in rows}
    if set(by) != set(ids):
        raise ValueError("Evidence pool identities must match scenario identities")
    for pid in ids:
        row = by[pid]
        if not isinstance(row.get("name"), str) or not row["name"].strip():
            raise ValueError("Player name evidence required")
        if row.get("eligible") is not True or not isinstance(row.get("source"), str) or not row["source"].strip():
            raise ValueError("Eligible player and source evidence required")
        if row.get("role") not in ("WK", "BAT", "AR", "BOWL") or row.get("side") not in ("A", "B"):
            raise ValueError("Source role and side required")
        for field in ("ownership", "captain_ownership", "vice_ownership"):
            value = row.get(field)
            if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 100):
                raise ValueError("Invalid ownership evidence")
    return ids, x, by


def _shares(x):
    """Return tie-aware shares without using player order to break score ties."""
    highest = x == x.max(axis=1, keepdims=True)
    top_score = highest / highest.sum(axis=1, keepdims=True)
    # Competition rank: all players tied at a qualifying score are included.
    ranks = 1 + (x[:, None, :] > x[:, :, None]).sum(axis=2)
    return top_score.mean(axis=0), (ranks <= 3).mean(axis=0), (ranks <= 11).mean(axis=0)


def classify_player(ownership, advantage):
    """Classify a player using scenario winning-XI leverage vs public ownership."""
    if ownership is None or advantage is None:
        return "Unclassified"
    if ownership >= 60 and advantage < 0:
        return "Potential trap"
    if ownership >= 50 and advantage >= 0:
        return "Strong core"
    if ownership <= 5 and advantage >= 15:
        return "Hidden trump"
    if ownership <= 30 and advantage > 0:
        return "Hidden gem"
    if ownership <= 40 and advantage > 0:
        return "Differential"
    if ownership <= 10 and advantage <= 0:
        return "Weak differential"
    return "Neutral"


def discover_gem_types(row, candidate):
    """Discover evidence-gated hidden gem archetypes (up to 15 types); never infers unattested roles."""
    detected = []
    for key, label, field, threshold in HIDDEN_GEM_ARCHETYPES:
        val = row.get(field)
        if val is None:
            continue
        if isinstance(threshold, bool):
            if val is threshold:
                detected.append({"type": key, "label": label, "evidence": f"{field}=true", "source": row["source"]})
        elif isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val) and val >= threshold:
            detected.append({"type": key, "label": label, "evidence": f"{field}={val}", "source": row["source"]})

    c_lev = candidate.get("captain_leverage_percentage_points")
    c_own = candidate.get("captain_ownership")
    if c_lev is not None and c_own is not None and c_own <= 5 and c_lev > 0:
        detected.append({"type": "hidden_captain", "label": "Hidden captain", "evidence": f"captain_leverage={c_lev:.2f}pp", "source": row["source"]})

    v_lev = candidate.get("vice_leverage_percentage_points")
    v_own = candidate.get("vice_ownership")
    if v_lev is not None and v_own is not None and v_own <= 5 and v_lev > 0:
        detected.append({"type": "hidden_vice_captain", "label": "Hidden vice-captain", "evidence": f"vice_leverage={v_lev:.2f}pp", "source": row["source"]})

    return detected


def _confidence_label(scenario_count, ownership, advantage):
    if ownership is None or advantage is None:
        return "INSUFFICIENT_OWNERSHIP_EVIDENCE"
    if scenario_count >= 50 and abs(advantage) >= 15:
        return "HIGH_SCENARIO_SEPARATION"
    if scenario_count >= 20 and abs(advantage) >= 5:
        return "MODERATE_SCENARIO_SEPARATION"
    return "LOW_SAMPLE_OR_MARGIN"


def analyze(player_ids, samples, rows, *, limit=5, scenario_labels=None):
    """Return ranked differential/trap and C/VC candidates with explicit uncertainty."""
    if type(limit) is not int or not 1 <= limit <= 10:
        raise ValueError("Report limit must be 1-10")
    ids, x, by = _check(player_ids, samples, rows, minimum_samples=2)
    top_score, top_three, top_eleven = _shares(x)
    q = np.quantile(x, [.1, .5, .9, .95, .99], axis=0)
    candidates = []
    role_changes = []
    for index, pid in enumerate(ids):
        row = by[pid]
        ownership = row.get("ownership")
        captain_ownership = row.get("captain_ownership")
        vice_ownership = row.get("vice_ownership")
        advantage = None if ownership is None else float(top_eleven[index] * 100 - ownership)
        cand = {"id": pid, "name": row["name"], "side": row["side"], "role": row["role"],
            "ownership": ownership, "top_score_share_ties_split": float(top_score[index]),
            "top_three_score_share_including_ties": float(top_three[index]),
            "top_eleven_score_share_including_ties": float(top_eleven[index]),
            "p50": float(q[1, index]), "p90": float(q[2, index]),
            "p95": float(q[3, index]), "p99": float(q[4, index]),
            "nonpositive_score_share": float(np.mean(x[:, index] <= 0)),
            "score_leverage_percentage_points": advantage, "source": row["source"],
            "captain_ownership": captain_ownership, "vice_ownership": vice_ownership,
            "captain_leverage_percentage_points": None if captain_ownership is None else float(top_score[index] * 100 - captain_ownership),
            "vice_leverage_percentage_points": None if vice_ownership is None else float(top_three[index] * 100 - vice_ownership),
            "classification": classify_player(ownership, advantage),
            "confidence": _confidence_label(len(x), ownership, advantage)}
        cand["gem_types"] = discover_gem_types(row, cand)
        cand["evidence"] = {
            "source": row["source"],
            "scenario_count": len(x),
            "archetypes": [g["type"] for g in cand["gem_types"]],
        }
        candidates.append(cand)
        if isinstance(row.get("role_change"), str) and row["role_change"].strip():
            role_changes.append({
                "id": pid, "name": row["name"], "side": row["side"],
                "role_change": row["role_change"].strip(), "source": row["source"],
                "score_leverage_percentage_points": advantage,
            })

    def ranked(key, predicate, count=limit):
        return sorted((row for row in candidates if predicate(row)), key=key, reverse=True)[:count]

    gems = ranked(lambda row: (row["score_leverage_percentage_points"], row["top_three_score_share_including_ties"], row["p95"]),
                  lambda row: row["ownership"] is not None and row["ownership"] <= 30 and row["score_leverage_percentage_points"] > 0)
    traps = ranked(lambda row: (row["score_leverage_percentage_points"], row["ownership"], row["nonpositive_score_share"]),
                   lambda row: row["ownership"] is not None and row["ownership"] >= 60 and row["score_leverage_percentage_points"] < 0,
                   min(3, limit))
    differentials = ranked(lambda row: (row["score_leverage_percentage_points"], row["top_three_score_share_including_ties"], row["p95"]),
                           lambda row: row["ownership"] is not None and row["ownership"] <= 40 and row["score_leverage_percentage_points"] > 0)
    hidden_c = ranked(lambda row: (row["captain_leverage_percentage_points"], row["top_score_share_ties_split"], row["p95"]),
                      lambda row: row["captain_leverage_percentage_points"] is not None and row["captain_ownership"] <= 5 and row["captain_leverage_percentage_points"] > 0,
                      min(3, limit))
    hidden_vc = ranked(lambda row: (row["vice_leverage_percentage_points"], row["top_three_score_share_including_ties"], row["p95"]),
                       lambda row: row["vice_leverage_percentage_points"] is not None and row["vice_ownership"] <= 5 and row["vice_leverage_percentage_points"] > 0,
                       min(3, limit))

    most_probable_scenario = None
    upset_scenarios = []
    if scenario_labels is not None:
        if not isinstance(scenario_labels, list) or len(scenario_labels) != len(x):
            raise ValueError("Scenario labels must align with scenario rows")
        counts = {}
        for label in scenario_labels:
            if isinstance(label, str) and label.strip():
                counts[label.strip()] = counts.get(label.strip(), 0) + 1
        ordered = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)
        if ordered:
            most_probable_scenario = {"scenario": ordered[0][0], "share": ordered[0][1] / len(x), "count": ordered[0][1]}
            upset_scenarios = [{"scenario": name, "share": cnt / len(x), "count": cnt} for name, cnt in ordered[1:4]]

    return {"status": "EVIDENCE_GATED_SCENARIO_DIFFERENTIAL_NOT_CALIBRATED",
            "scenario_count": len(x), "rank_probability_calibrated": False,
            "ownership_status": "CALLER_SUPPLIED_NOT_INDEPENDENTLY_VERIFIED",
            "player_metrics": candidates, "top_hidden_gems": gems, "top_hidden_captains": hidden_c,
            "top_hidden_vice_captains": hidden_vc, "top_differential_players": differentials,
            "top_overselected_traps": traps, "unexpected_role_changes": role_changes[:min(3, limit)],
            "most_probable_match_winning_scenario": most_probable_scenario,
            "alternative_upset_scenarios": upset_scenarios,
            "candidate_strategies": list(GL_COMBINATION_STRATEGIES),
            "method": "UNCONSTRAINED_SCENARIO_SCORE_RANKS_NOT_LEGAL_WINNING_XI_OR_CONTEST_RANK",
            "classification_thresholds": {"hidden_gem_max_player_ownership": 30,
                "differential_max_player_ownership": 40, "trap_min_player_ownership": 60,
                "hidden_captain_max_ownership": 5, "hidden_vice_captain_max_ownership": 5,
                "validated_winning_thresholds": False},
            "limitations": ["Finite scenario frequency is not calibrated future probability",
                            "Top-11 scoring frequency is not legal winning-XI inclusion",
                            "Low ownership alone never qualifies a hidden gem",
                            "Unknown ownership is excluded from the affected ranking, never treated as zero",
                            "Unexpected role changes require source-attested tactical inputs",
                            "No actual opponent field, completed leaderboard or guaranteed Rank 1"]}


def cvc_metrics(player_ids, samples, rows, *, lineup, captain, vice_captain, field=None):
    """Measure one chosen C/VC pair and optional generated-field duplication risk."""
    ids, x, by = _check(player_ids, samples, rows, minimum_samples=2)
    if captain == vice_captain or captain not in lineup or vice_captain not in lineup or len(lineup) != 11 or len(set(lineup)) != 11:
        raise ValueError("Distinct captain, vice-captain and eleven lineup players required")
    if any(pid not in by for pid in lineup):
        raise ValueError("Lineup identities must be in the evidence pool")
    indices = {pid: index for index, pid in enumerate(ids)}
    c, v = indices[captain], indices[vice_captain]
    top_score, top_three, _ = _shares(x)
    weights = np.zeros(22)
    for pid in lineup:
        weights[indices[pid]] = 1
    weights[c], weights[v] = 2, 1.5
    scores = x @ weights
    own_c = by[captain].get("captain_ownership")
    own_v = by[vice_captain].get("vice_ownership")
    duplicates = None if field is None else int(field.duplicate_count([indices[pid] for pid in lineup], c, v))
    c_adv = None if own_c is None else float(top_score[c] * 100 - own_c)
    v_adv = None if own_v is None else float(top_three[v] * 100 - own_v)
    return {"status": "CONDITIONAL_CVC_SCENARIO_DIAGNOSTIC_NOT_CALIBRATED",
            "scenario_count": len(x), "captain_id": captain, "vice_captain_id": vice_captain,
            "top_scorer_frequency_ties_split": float(top_score[c]),
            "top_three_frequency_including_ties": float(top_three[c]),
            "highest_scorer_probability": float(top_score[c]),
            "top_three_scorer_probability": float(top_three[c]),
            "captain_ownership": own_c, "vice_ownership": own_v,
            "captain_ownership_advantage": c_adv,
            "vice_ownership_advantage": v_adv,
            "multiplier_advantage": None if c_adv is None or v_adv is None else float(c_adv + 0.5 * v_adv),
            "scenario_specific_scoring_ceiling": {
                "p90": float(np.quantile(scores, .90)),
                "p95": float(np.quantile(scores, .95)),
                "p99": float(np.quantile(scores, .99)),
            },
            "p95_team_score": float(np.quantile(scores, .95)),
            "p99_team_score": float(np.quantile(scores, .99)),
            "captain_failure_frequency": float(np.mean(x[:, c] <= 0)),
            "failure_probability": float(np.mean(x[:, c] <= 0)),
            "captain_failure_definition": "SIMULATED_FANTASY_POINTS_LESS_THAN_OR_EQUAL_TO_ZERO",
            "team_below_own_median_frequency": float(np.mean(scores < np.median(scores))),
            "exact_duplicate_entries": duplicates,
            "exact_team_duplication_risk": None if field is None else duplicates / len(field.rosters),
            "duplicate_entry_frequency": None if field is None else duplicates / len(field.rosters),
            "duplicate_field_status": None if field is None else field.ownership_assumptions["status"],
            "duplicate_field_scope": None if field is None else "GENERATED_SYNTHETIC_NOT_OBSERVED",
            "rank_probability_calibrated": False}


def optimize_hidden_cvc(player_ids, samples, rows, *, lineup, field=None, limit=3,
                        allowed_captains=None, allowed_vices=None):
    """Rank candidate (captain, vice_captain) pairs within a legal 11-player lineup."""
    if type(limit) is not int or not 1 <= limit <= 10:
        raise ValueError("Limit must be 1-10")
    pairs = []
    for cap in lineup:
        for vc in lineup:
            if (cap == vc or (allowed_captains is not None and cap not in allowed_captains)
                    or (allowed_vices is not None and vc not in allowed_vices)):
                continue
            metrics = cvc_metrics(player_ids, samples, rows, lineup=lineup, captain=cap, vice_captain=vc, field=field)
            if metrics["captain_ownership_advantage"] is None or metrics["vice_ownership_advantage"] is None:
                continue
            pairs.append(metrics)
    pairs.sort(key=lambda m: (m["multiplier_advantage"], m["p95_team_score"], -m["failure_probability"]), reverse=True)
    return pairs[:limit]



def estimate_duplication(rows, lineup_indices, captain_idx, vice_idx, *, contest_size=1_000_000, clustering_factor=150.0):
    """Estimate expected contest duplicates without double-counting C/VC or exceeding 1.0 prob."""
    if contest_size < 1:
        raise ValueError("Contest size must be positive")
    flex_prod = 1.0
    for idx in lineup_indices:
        if idx == captain_idx or idx == vice_idx:
            continue
        row = rows[idx]
        own = row.get("ownership")
        c_own = row.get("captain_ownership") or 0.0
        v_own = row.get("vice_ownership") or 0.0
        flex = 0.25 if own is None else max(0.02, (own - c_own - v_own) / 100.0)
        flex_prod *= flex
    c_prob = max(0.005, ((rows[captain_idx].get("captain_ownership") or 2.0) / 100.0))
    v_prob = max(0.005, ((rows[vice_idx].get("vice_ownership") or 2.0) / 100.0))
    raw_prob = min(1.0, flex_prod * c_prob * v_prob * clustering_factor)
    return float(contest_size * raw_prob)


def duplication_adjusted_gl_score(tail_net_gain, est_duplicates, penalty_power=0.35):
    """Penalize duplication monotonically for both positive and negative tail net gains."""
    dup_penalty = 1.0 + max(0.0, float(est_duplicates))
    factor = dup_penalty ** penalty_power
    return float(tail_net_gain / factor) if tail_net_gain > 0 else float(tail_net_gain * factor)


def _valid_portfolio_xi(idxs, rows, rules):
    if len(idxs) != 11 or len(set(idxs)) != 11:
        return False
    from .lineup_research import credit_units
    credits = sum(credit_units(rows[i]["credits"]) for i in idxs)
    if credits > credit_units(rules["credit_budget"]):
        return False
    if "exact_credit_targets" in rules and credits not in {credit_units(v) for v in rules["exact_credit_targets"]}:
        return False
    if not credit_units(rules.get("min_credits", 0)) <= credits <= credit_units(rules.get("max_credits", rules["credit_budget"])):
        return False
    max_side = int(rules.get("max_per_side", 7))
    side_a = sum(1 for i in idxs if rows[i]["side"] == "A")
    if side_a > max_side or (11 - side_a) > max_side:
        return False
    role_limits = rules.get("role_limits", {"WK": (1, 4), "BAT": (1, 8), "AR": (1, 8), "BOWL": (1, 8)})
    counts = {"WK": 0, "BAT": 0, "AR": 0, "BOWL": 0}
    for i in idxs:
        counts[rows[i]["role"]] += 1
    for role, bounds in role_limits.items():
        if not (bounds[0] <= counts.get(role, 0) <= bounds[1]):
            return False
    return True


def optimize_gl_portfolio(
    player_ids,
    samples,
    rows,
    *,
    rules,
    total_teams=5,
    min_lineup_diff=3,
    max_player_exposure=0.65,
    max_trump_exposure=0.45,
    trump_own_threshold=25.0,
    tail_percentile=95.0,
    contest_size=1_000_000,
    n_candidates=1200,
    seed=42,
):
    """Build a diversified GL portfolio from real DISHA scenario draws (uncalibrated research)."""
    ids, x, by = _check(player_ids, samples, rows, minimum_samples=2)
    ordered_rows = [by[pid] for pid in ids]
    _, _, top_eleven = _shares(x)
    own_pct = np.array([25.0 if r.get("ownership") is None else float(r["ownership"]) for r in ordered_rows])
    m_bar = np.array([
        1.0 if r.get("ownership") is None else (
            max(0.0, r["ownership"] - (r.get("captain_ownership") or 0.0) - (r.get("vice_ownership") or 0.0)) * 1.0
            + (r.get("vice_ownership") or 0.0) * 1.5
            + (r.get("captain_ownership") or 0.0) * 2.0
        ) / 100.0
        for r in ordered_rows
    ])
    field_scores = x @ m_bar

    rel_leverage = top_eleven / np.maximum(own_pct / 100.0, 0.03)
    weights = (np.maximum(top_eleven, 1e-4) ** 1.2) * (np.minimum(rel_leverage, 3.0) ** 0.6)
    w_sum = float(weights.sum())
    weights = (weights / w_sum) if w_sum > 0 and math.isfinite(w_sum) else np.ones(len(ids)) / len(ids)

    rng = np.random.default_rng(seed)
    seen = set()
    candidates = []
    for _ in range(n_candidates):
        idxs = sorted(rng.choice(len(ids), size=11, replace=False, p=weights).tolist())
        key = tuple(idxs)
        if key in seen or not _valid_portfolio_xi(idxs, ordered_rows, rules):
            continue
        seen.add(key)
        base_scores = x[:, idxs].sum(axis=1)
        best = None
        for c_idx in idxs:
            for vc_idx in idxs:
                if vc_idx == c_idx:
                    continue
                if any(key in rules and (ordered_rows[i].get(field) is None or ordered_rows[i][field] > rules[key])
                       for i, key, field in ((c_idx, "max_captain_ownership", "captain_ownership"),
                                             (vc_idx, "max_vice_ownership", "vice_ownership"))):
                    continue
                lineup_scores = base_scores + x[:, c_idx] + 0.5 * x[:, vc_idx]
                tail_net_gain = float(np.percentile(lineup_scores - field_scores, tail_percentile))
                est_dups = estimate_duplication(ordered_rows, idxs, c_idx, vc_idx, contest_size=contest_size)
                gl_score = duplication_adjusted_gl_score(tail_net_gain, est_dups)
                if best is None or gl_score > best["gl_score"]:
                    best = {
                        "player_indices": idxs,
                        "player_ids": [ids[i] for i in idxs],
                        "captain_id": ids[c_idx],
                        "vice_captain_id": ids[vc_idx],
                        "tail_net_gain": tail_net_gain,
                        "est_duplicates": est_dups,
                        "gl_score": gl_score,
                    }
        if best is not None:
            candidates.append(best)

    candidates.sort(key=lambda c: c["gl_score"], reverse=True)
    portfolio = []
    exposure = np.zeros(len(ids), dtype=int)
    for cand in candidates:
        if len(portfolio) >= total_teams:
            break
        if any(len(set(cand["player_ids"]) - set(ex["player_ids"])) < min_lineup_diff for ex in portfolio):
            continue
        if any(
            (exposure[i] + 1) / total_teams > (
                max_trump_exposure if own_pct[i] <= trump_own_threshold else max_player_exposure
            ) + 1e-6
            for i in cand["player_indices"]
        ):
            continue
        for i in cand["player_indices"]:
            exposure[i] += 1
        portfolio.append({k: v for k, v in cand.items() if k != "player_indices"})

    return {
        "status": "GL_PORTFOLIO_RESEARCH_NOT_CALIBRATED",
        "validated": False,
        "rank_probability_calibrated": False,
        "teams": portfolio,
        "requested_teams": total_teams,
        "complete": len(portfolio) == total_teams,
        "contest_size": contest_size,
        "limitations": [
            "Duplication clustering factor (150x) and exposure caps are uncalibrated research heuristics",
            "Scenario tail net gain is not calibrated contest-rank probability",
        ],
    }



def estimate_rank1_importance_sampling(team_scores, target_winning_score, *, n_importance_samples=20000, seed=42):
    """Estimate rare Rank-1 tail probability P(S >= target) via adaptive normal importance tilting."""
    scores = np.asarray(team_scores, dtype=float)
    if scores.ndim != 1 or len(scores) < 20 or not np.isfinite(scores).all():
        raise ValueError("Require at least 20 finite team scores")
    if not math.isfinite(target_winning_score):
        raise ValueError("Finite target_winning_score required")
    if type(n_importance_samples) is not int or n_importance_samples < 100:
        raise ValueError("n_importance_samples must be an integer >= 100")

    mu = float(np.mean(scores))
    sigma = max(1e-6, float(np.std(scores, ddof=1)))
    # Shift proposal mean to target_winning_score for rare right-tail sampling.
    shift = max(0.0, float(target_winning_score) - mu)
    proposal_mu = mu + shift
    rng = np.random.default_rng(seed)
    draws = rng.normal(loc=proposal_mu, scale=sigma, size=n_importance_samples)

    # Log likelihood ratio log(p(x)/q(x)) under N(mu, sigma^2) vs N(proposal_mu, sigma^2).
    log_weights = -0.5 * (((draws - mu) / sigma) ** 2 - ((draws - proposal_mu) / sigma) ** 2)
    weights = np.exp(np.clip(log_weights, -700.0, 50.0))
    indicators = (draws >= target_winning_score).astype(float)
    weighted = indicators * weights

    est_prob = float(np.mean(weighted))
    se = float(np.std(weighted, ddof=1) / math.sqrt(n_importance_samples))
    w_sum = float(np.sum(weights))
    w_sq_sum = float(np.sum(weights ** 2))
    ess = float((w_sum ** 2) / w_sq_sum) if w_sq_sum > 0 else 0.0
    ci_low = max(0.0, est_prob - 1.96 * se)
    ci_high = min(1.0, est_prob + 1.96 * se)
    return {
        "status": "RANK1_IMPORTANCE_SAMPLING_NOT_CALIBRATED",
        "target_winning_score": float(target_winning_score),
        "estimated_probability": est_prob,
        "standard_error": se,
        "confidence_interval_95": [ci_low, ci_high],
        "effective_sample_size": ess,
        "n_importance_samples": n_importance_samples,
        "rank_probability_calibrated": False,
    }


def calibrate_contest_v1_1(snapshots):
    """Validate and summarize Contract v1.1 pre-lock ownership + post-match calibration."""
    if not isinstance(snapshots, list) or not snapshots:
        raise ValueError("Non-empty snapshots list required")
    qualifying = 0
    rejected = 0
    player_errors = []
    in_p10_p90 = 0
    total_player_evals = 0
    winning_score_errors = []

    for snap in snapshots:
        if not isinstance(snap, dict):
            rejected += 1
            continue
        p_sum = snap.get("player_ownership_sum")
        c_sum = snap.get("captain_ownership_sum")
        v_sum = snap.get("vice_ownership_sum")
        if p_sum is None or not (1085.0 <= float(p_sum) <= 1115.0):
            rejected += 1
            continue
        if (c_sum is not None and not (97.0 <= float(c_sum) <= 103.0)) or (v_sum is not None and not (97.0 <= float(v_sum) <= 103.0)):
            rejected += 1
            continue
        qualifying += 1

        for p in snap.get("players", []):
            if all(k in p and p[k] is not None for k in ("predicted_mean", "p10", "p90", "actual_points")):
                total_player_evals += 1
                player_errors.append(abs(float(p["predicted_mean"]) - float(p["actual_points"])))
                if float(p["p10"]) <= float(p["actual_points"]) <= float(p["p90"]):
                    in_p10_p90 += 1

        if snap.get("predicted_winning_score") is not None and snap.get("actual_winning_score") is not None:
            winning_score_errors.append(abs(float(snap["predicted_winning_score"]) - float(snap["actual_winning_score"])))

    coverage = (in_p10_p90 / total_player_evals) if total_player_evals else None
    mae = (sum(player_errors) / len(player_errors)) if player_errors else None
    win_mae = (sum(winning_score_errors) / len(winning_score_errors)) if winning_score_errors else None
    calibrated = qualifying >= 10 and coverage is not None and 0.65 <= coverage <= 0.92 and win_mae is not None

    return {
        "contract_version": "v1.1",
        "qualifying_contests": qualifying,
        "rejected_contests": rejected,
        "player_eval_count": total_player_evals,
        "player_mae": mae,
        "p10_p90_coverage": coverage,
        "winning_score_mae": win_mae,
        "coverage_screen_passed": bool(calibrated),
        "full_fantasy_calibrated": False,
        "actual_calibration_established": False,
        "status": "DESCRIPTIVE_SNAPSHOTS_REQUIRE_LINKED_RANK_OUTCOMES",
    }
