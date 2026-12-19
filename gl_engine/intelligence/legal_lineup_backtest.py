"""Historical legal-lineup backtesting with explicit evidence and no contest-rank claims.

Predictions must be frozen before match start. Roles, credits, rules and actual
points are caller-supplied evidence, not inferred from scorecards. The runner
never fabricates opponents, exact-lineup duplication or platform-awarded points.
"""
import math
from datetime import datetime

import numpy as np

from .lineup_research import credit_units, optimize, ROLES, _all_rosters, _enumerate_legal_optimum

INPUT_VERSION = "disha.legal-lineup-backtest.input.v1"
REPORT_VERSION = "disha.legal-lineup-backtest.report.v1"


def _time(value, field):
    if not isinstance(value, str):
        raise ValueError(f"{field} required")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"Invalid {field}") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{field} must include timezone")
    return parsed


def _constraints(rules):
    if not isinstance(rules, dict):
        raise ValueError("Contest rules required")
    min_credits = credit_units(rules.get("min_credits", 0), "minimum credits")
    max_credits = credit_units(rules.get("max_credits", rules["credit_budget"]), "maximum credits")
    if "exact_credits" in rules:
        min_credits = max_credits = credit_units(rules["exact_credits"], "exact credits")
    if min_credits > max_credits:
        raise ValueError("Minimum credits exceed maximum credits")
    maximum = rules["max_per_side"]
    if type(maximum) is not int:
        raise ValueError("Integer team maximum required")
    limits = rules["role_limits"]
    if not isinstance(limits, dict) or set(limits) != set(ROLES):
        raise ValueError("Every role limit required")
    return min_credits, max_credits, maximum, limits, float(rules["captain_multiplier"]), float(rules["vice_multiplier"])


def _roster_indices(pool, rules):
    """Independent vectorized legal-roster mask; never invents a player pool."""
    min_credits, max_credits, maximum, limits, _, _ = _constraints(rules)
    n = len(pool)
    credits = np.asarray([credit_units(p["credits"]) for p in pool], dtype=np.int64)
    sides = np.asarray([p["side"] for p in pool])
    roles = np.asarray([p["role"] for p in pool])
    all_rosters = _all_rosters(n)
    keep = np.zeros(len(all_rosters), dtype=bool)
    for start in range(0, len(all_rosters), 8192):
        idx = all_rosters[start:start + 8192]
        ok = (credits[idx].sum(axis=1) >= min_credits) & (credits[idx].sum(axis=1) <= max_credits)
        for side in ("A", "B"):
            ok &= (sides[idx] == side).sum(axis=1) <= maximum
        for role in ROLES:
            lo, hi = limits[role]
            count = (roles[idx] == role).sum(axis=1)
            ok &= (count >= lo) & (count <= hi)
        keep[start:start + len(idx)] = ok
    return all_rosters[keep]


def _selection_points(values, selection, captain_multiplier, vice_multiplier):
    roster = selection["roster_indices"]
    return float(values[roster].sum() + (captain_multiplier - 1) * values[selection["captain_index"]]
                 + (vice_multiplier - 1) * values[selection["vice_captain_index"]])


def _bootstrap(values, seed):
    values = np.asarray(values, dtype=float)
    if len(values) < 2:
        return None
    rng = np.random.default_rng(seed)
    means = values[rng.integers(0, len(values), (2000, len(values)))].mean(axis=1)
    return np.quantile(means, [.025, .975]).tolist()


def evaluate(document, *, random_lineups=10_000, seed=42):
    if not isinstance(document, dict) or document.get("schema_version") != INPUT_VERSION:
        raise ValueError("Unsupported legal backtest input")
    matches = document.get("matches")
    if not isinstance(matches, list) or not matches:
        raise ValueError("At least one historical match required")
    if type(random_lineups) is not int or not 100 <= random_lineups <= 100_000:
        raise ValueError("Random legal comparison universe must be 100-100000")
    rows = []
    seen = set()
    for match in matches:
        match_id = match.get("match_id")
        if not isinstance(match_id, str) or not match_id or match_id in seen:
            raise ValueError("Unique match_id required")
        seen.add(match_id)
        start = _time(match.get("match_start_utc"), "match start")
        frozen = _time(match.get("prediction_frozen_at"), "prediction freeze")
        if frozen >= start:
            raise ValueError("Predictions must be frozen before match start")
        if match.get("contest_rules_verified") is not True:
            raise ValueError("Verified historical contest rules required")
        if type(match.get("pre_match_pool_verified")) is not bool or type(match.get("platform_points_verified")) is not bool:
            raise ValueError("Explicit pool and platform-point verification flags required")
        if not isinstance(match.get("prediction_source"), str) or not match["prediction_source"].strip():
            raise ValueError("Prediction source required")
        if not isinstance(match.get("actual_points_source"), str) or not match["actual_points_source"].strip():
            raise ValueError("Actual points source required")
        source_pool = match.get("pool")
        if not isinstance(source_pool, list) or not 22 <= len(source_pool) <= 25:
            raise ValueError("Backtest pool must contain 22-25 explicitly evidenced players")
        if math.comb(len(source_pool), 11) > 5_000_000:
            raise ValueError("Pool too large for exact legal-roster audit")
        pool = []
        ids = []
        for source in source_pool:
            if not isinstance(source, dict) or set(source) != {"id", "role", "credits", "side", "source"}:
                raise ValueError("Exact historical player evidence fields required")
            if source["role"] not in ROLES or source["side"] not in ("A", "B"):
                raise ValueError("Invalid historical player role or side")
            if not isinstance(source["source"], str) or not source["source"].strip():
                raise ValueError("Player evidence source required")
            if source["id"] in ids:
                raise ValueError("Duplicate historical player")
            ids.append(source["id"])
            pool.append({**source, "ownership": 0.0})
        predictions = match.get("predicted_points")
        actual = match.get("actual_points")
        if not isinstance(predictions, dict) or not isinstance(actual, dict) or set(predictions) != set(ids) or set(actual) != set(ids):
            raise ValueError("Predictions and actual points must align with pool")
        means, lo, med, hi = [], [], [], []
        for pid in ids:
            p = predictions[pid]
            if not isinstance(p, dict) or set(p) != {"mean", "p10", "p50", "p90"}:
                raise ValueError("Prediction quantiles required")
            values = [p[key] for key in ("mean", "p10", "p50", "p90")]
            if any(type(value) not in (int, float) or not np.isfinite(value) for value in values):
                raise ValueError("Invalid prediction")
            if not p["p10"] <= p["p50"] <= p["p90"]:
                raise ValueError("Prediction quantiles out of order")
            if type(actual[pid]) not in (int, float) or not np.isfinite(actual[pid]):
                raise ValueError("Invalid actual points")
            means.append(float(p["mean"]))
            lo.append(float(p["p10"]))
            med.append(float(p["p50"]))
            hi.append(float(p["p90"]))
        rules = match["rules"]
        report = {"research_only": True, "player_ids": ids,
                  "players": [{"id": pid, "name": pid, "side": pool[i]["side"],
                               "mean": means[i], "quantiles": [lo[i], med[i], hi[i]]}
                              for i, pid in enumerate(ids)]}
        optimal = optimize(report, pool, rules, "SL", 0)
        model_selection = {
            "roster_indices": [ids.index(p["id"]) for p in optimal["players"]],
            "captain_index": ids.index(next(p["id"] for p in optimal["players"] if p["captain"])),
            "vice_captain_index": ids.index(next(p["id"] for p in optimal["players"] if p["vice_captain"])),
        }
        min_credits, max_credits, maximum, limits, cm, vm = _constraints(rules)
        credits = [credit_units(p["credits"]) for p in pool]
        sides = np.asarray([p["side"] for p in pool])
        roles = np.asarray([p["role"] for p in pool])
        kwargs = dict(min_credits=min_credits, max_credits=max_credits, maximum=maximum,
                      role_limits=limits, captain_multiplier=cm, vice_multiplier=vm)
        mean_audit = _enumerate_legal_optimum(np.asarray(means), credits, sides, roles, **kwargs)
        actual_values = np.asarray([float(actual[pid]) for pid in ids])
        hindsight = _enumerate_legal_optimum(actual_values, credits, sides, roles, **kwargs)
        legal = _roster_indices(pool, rules)
        if len(legal) != mean_audit["legal_lineup_count"] or len(legal) != optimal["optimization_proof"]["legal_lineup_count"]:
            raise RuntimeError("Legal-roster audit mismatch")
        if hindsight["best_selection"] is None:
            raise ValueError("No legal hindsight lineup")
        rng = np.random.default_rng(seed)
        chosen = legal[rng.integers(0, len(legal), size=min(random_lineups, len(legal)))]
        first = rng.integers(0, 11, size=len(chosen))
        second = (first + 1 + rng.integers(0, 10, size=len(chosen))) % 11
        random_points = (actual_values[chosen].sum(axis=1)
                         + (cm - 1) * actual_values[chosen[np.arange(len(chosen)), first]]
                         + (vm - 1) * actual_values[chosen[np.arange(len(chosen)), second]])
        model_points = _selection_points(actual_values, model_selection, cm, vm)
        mean_points = _selection_points(actual_values, mean_audit["best_selection"], cm, vm)
        hindsight_points = hindsight["best_objective"]
        percentile = float((np.sum(random_points < model_points) + .5 * np.sum(random_points == model_points)) / len(random_points))
        rows.append({
            "match_id": match_id, "match_date": match["match_start_utc"],
            "pool_size": len(pool), "legal_lineup_count": len(legal),
            "c_v_assignments_per_lineup": 110,
            "legal_c_v_assignment_count": len(legal) * 110,
            "model_points": model_points, "mean_legal_baseline_points": mean_points,
            "hindsight_legal_optimum_points": hindsight_points,
            "model_regret": hindsight_points - model_points,
            "mean_baseline_regret": hindsight_points - mean_points,
            "model_minus_mean_baseline": model_points - mean_points,
            "random_legal_mean_points": float(random_points.mean()),
            "model_percentile_vs_random_legal": percentile,
            "model_top_quartile_vs_random_legal": percentile >= .75,
            "model_top_1pct_vs_random_legal": percentile >= .99,
            "random_lineup_sample_size": len(chosen),
            "model_lineup": model_selection,
            "mean_legal_lineup": mean_audit["best_selection"],
            "hindsight_legal_lineup": hindsight["best_selection"],
            "optimizer_proof": optimal["optimization_proof"],
            "scoring_rule_version": match.get("scoring_rule_version"),
            "platform_points_verified": match["platform_points_verified"],
            "pre_match_pool_verified": match["pre_match_pool_verified"],
        })
    model = np.asarray([r["model_points"] for r in rows])
    mean = np.asarray([r["mean_legal_baseline_points"] for r in rows])
    regret = np.asarray([r["model_regret"] for r in rows])
    baseline_regret = np.asarray([r["mean_baseline_regret"] for r in rows])
    return {
        "schema_version": REPORT_VERSION,
        "status": "LEGAL_BACKTEST_DEVELOPMENT_NOT_CONTEST_RANK",
        "qualification_go": False,
        "matches": len(rows),
        "role_credit_constraints_verified": all(r["pre_match_pool_verified"] for r in rows),
        "legal_constraints_satisfied": True,
        "actual_contest_rank_verified": False,
        "platform_points_verified": all(r["platform_points_verified"] for r in rows),
        "pre_match_pool_verified": all(r["pre_match_pool_verified"] for r in rows),
        "model_points_mean": float(model.mean()),
        "mean_legal_baseline_points_mean": float(mean.mean()),
        "model_regret_mean": float(regret.mean()),
        "mean_baseline_regret_mean": float(baseline_regret.mean()),
        "model_minus_mean_baseline_mean": float(np.mean(model - mean)),
        "model_minus_mean_baseline_ci95": _bootstrap(model - mean, seed),
        "model_random_percentile_mean": float(np.mean([r["model_percentile_vs_random_legal"] for r in rows])),
        "model_top_quartile_rate": float(np.mean([r["model_top_quartile_vs_random_legal"] for r in rows])),
        "model_top_1pct_rate": float(np.mean([r["model_top_1pct_vs_random_legal"] for r in rows])),
        "rows": rows,
    }
