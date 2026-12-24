"""Evidence-gated differential, hidden-gem and C/VC intelligence.

Candidates are ranked by scenario outcomes relative to supplied ownership, not by
low ownership alone. Frequencies describe the supplied finite scenario block;
they are not calibrated future probabilities, real contest ranks or guarantees.
"""
import math

import numpy as np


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


def analyze(player_ids, samples, rows, *, limit=5):
    """Return ranked differential/trap and C/VC candidates with explicit uncertainty."""
    if type(limit) is not int or not 1 <= limit <= 10:
        raise ValueError("Report limit must be 1-10")
    ids, x, by = _check(player_ids, samples, rows, minimum_samples=2)
    top_score, top_three, top_eleven = _shares(x)
    q = np.quantile(x, [.1, .5, .9, .95, .99], axis=0)
    candidates = []
    for index, pid in enumerate(ids):
        row = by[pid]
        ownership = row.get("ownership")
        captain_ownership = row.get("captain_ownership")
        vice_ownership = row.get("vice_ownership")
        advantage = None if ownership is None else float(top_eleven[index] * 100 - ownership)
        candidates.append({"id": pid, "name": row["name"], "side": row["side"], "role": row["role"],
            "ownership": ownership, "top_score_share_ties_split": float(top_score[index]),
            "top_three_score_share_including_ties": float(top_three[index]),
            "top_eleven_score_share_including_ties": float(top_eleven[index]),
            "p50": float(q[1, index]), "p90": float(q[2, index]),
            "p95": float(q[3, index]), "p99": float(q[4, index]),
            "nonpositive_score_share": float(np.mean(x[:, index] <= 0)),
            "score_leverage_percentage_points": advantage, "source": row["source"],
            "captain_ownership": captain_ownership, "vice_ownership": vice_ownership,
            "captain_leverage_percentage_points": None if captain_ownership is None else float(top_score[index] * 100 - captain_ownership),
            "vice_leverage_percentage_points": None if vice_ownership is None else float(top_three[index] * 100 - vice_ownership)})

    def ranked(key, predicate, count=limit):
        return sorted((row for row in candidates if predicate(row)), key=key, reverse=True)[:count]

    gems = ranked(lambda row: (row["score_leverage_percentage_points"], row["top_three_score_share_including_ties"], row["p95"]),
                  lambda row: row["ownership"] is not None and row["ownership"] <= 30 and row["score_leverage_percentage_points"] > 0)
    traps = ranked(lambda row: (row["score_leverage_percentage_points"], row["ownership"], row["nonpositive_score_share"]),
                   lambda row: row["ownership"] is not None and row["ownership"] >= 60 and row["score_leverage_percentage_points"] < 0)
    differentials = ranked(lambda row: (row["score_leverage_percentage_points"], row["top_three_score_share_including_ties"], row["p95"]),
                           lambda row: row["ownership"] is not None and row["ownership"] <= 40 and row["score_leverage_percentage_points"] > 0)
    hidden_c = ranked(lambda row: (row["captain_leverage_percentage_points"], row["top_score_share_ties_split"], row["p95"]),
                      lambda row: row["captain_leverage_percentage_points"] is not None and row["captain_ownership"] <= 5 and row["captain_leverage_percentage_points"] > 0,
                      min(3, limit))
    hidden_vc = ranked(lambda row: (row["vice_leverage_percentage_points"], row["top_three_score_share_including_ties"], row["p95"]),
                       lambda row: row["vice_leverage_percentage_points"] is not None and row["vice_ownership"] <= 5 and row["vice_leverage_percentage_points"] > 0,
                       min(3, limit))
    return {"status": "EVIDENCE_GATED_SCENARIO_DIFFERENTIAL_NOT_CALIBRATED",
            "scenario_count": len(x), "rank_probability_calibrated": False,
            "ownership_status": "CALLER_SUPPLIED_NOT_INDEPENDENTLY_VERIFIED",
            "top_hidden_gems": gems, "top_hidden_captains": hidden_c,
            "top_hidden_vice_captains": hidden_vc, "top_differential_players": differentials,
            "top_overselected_traps": traps, "unexpected_role_changes": [],
            "most_probable_match_winning_scenario": None, "alternative_upset_scenarios": [],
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
    return {"status": "CONDITIONAL_CVC_SCENARIO_DIAGNOSTIC_NOT_CALIBRATED",
            "scenario_count": len(x), "captain_id": captain, "vice_captain_id": vice_captain,
            "top_scorer_frequency_ties_split": float(top_score[c]),
            "top_three_frequency_including_ties": float(top_three[c]),
            "captain_ownership": own_c, "vice_ownership": own_v,
            "captain_ownership_advantage": None if own_c is None else float(top_score[c] * 100 - own_c),
            "vice_ownership_advantage": None if own_v is None else float(top_three[v] * 100 - own_v),
            "p95_team_score": float(np.quantile(scores, .95)),
            "p99_team_score": float(np.quantile(scores, .99)),
            "captain_failure_frequency": float(np.mean(x[:, c] <= 0)),
            "captain_failure_definition": "SIMULATED_FANTASY_POINTS_LESS_THAN_OR_EQUAL_TO_ZERO",
            "team_below_own_median_frequency": float(np.mean(scores < np.median(scores))),
            "exact_duplicate_entries": duplicates,
            "duplicate_entry_frequency": None if field is None else duplicates / len(field.rosters),
            "duplicate_field_status": None if field is None else field.ownership_assumptions["status"],
            "duplicate_field_scope": None if field is None else "GENERATED_SYNTHETIC_NOT_OBSERVED",
            "rank_probability_calibrated": False}
