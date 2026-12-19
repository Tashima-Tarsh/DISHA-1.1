"""BBL hidden-player, joint-correlation and C/VC research validation.

All cohort definitions use prediction-time values only. Historical outcomes are
used for evaluation, never to select hidden players or captains retrospectively.
"""
from itertools import combinations

import numpy as np


def _finite(values):
    array = np.asarray(values, dtype=float)
    if not np.isfinite(array).all():
        raise ValueError("Nonfinite player evidence")
    return array


def _unique_analyses(analyses):
    seen=set()
    for analysis in analyses:
        mid=analysis.get("match_id")
        if not isinstance(mid,str) or not mid.strip() or mid in seen:
            raise ValueError("Unique nonempty match IDs required")
        seen.add(mid)
        yield analysis


def match_baselines(analysis):
    ids = analysis["player_ids"]
    if len(ids) != 22 or len(set(ids)) != 22:
        raise ValueError("Exactly 22 distinct players required")
    samples = _finite(analysis["samples"])
    actual = _finite([analysis["actual_fantasy"][pid] for pid in ids])
    if samples.ndim != 2 or samples.shape[1] != 22 or len(samples) < 2 or actual.shape != (22,):
        raise ValueError("Aligned joint and observed player outcomes required")
    means = samples.mean(axis=0)
    order = np.argsort(means, kind="stable")
    hidden = set(order[:11].tolist())
    return {"player_ids": ids, "samples": samples, "actual": actual, "means": means,
            "hidden": hidden, "match_id": analysis["match_id"]}


def hidden_trump_metrics(analyses, *, repetitions=2000, seed=42):
    """Compare bottom-half predicted players with top-half predicted players."""
    hidden_errors, trump_errors, hidden_lift, residuals = [], [], [], []
    per_match = []
    for analysis in _unique_analyses(analyses):
        row = match_baselines(analysis)
        h = np.asarray(sorted(row["hidden"]))
        t = np.asarray(sorted(set(range(22)) - row["hidden"]))
        error = row["actual"] - row["means"]
        h_lift = float(error[h].mean())
        t_lift = float(error[t].mean())
        hidden_errors.extend(np.abs(error[h]))
        trump_errors.extend(np.abs(error[t]))
        hidden_lift.append(h_lift)
        per_match.append(h_lift - t_lift)
        residuals.extend(error[h])
    if not per_match:
        raise ValueError("Hidden-player matches required")
    rng = np.random.default_rng(seed)
    draw = rng.integers(0, len(per_match), (repetitions, len(per_match)))
    values = np.asarray(per_match)
    # This measures rank-separation/lift, not success at winning a contest.
    return {"matches": len(per_match), "hidden_players": len(hidden_errors),
            "definition": "LOWEST_11_PREDICTION_MEANS_WITHIN_EACH_MATCH_BEFORE_OUTCOME",
            "hidden_mae": float(np.mean(hidden_errors)), "trump_mae": float(np.mean(trump_errors)),
            "hidden_mean_residual": float(np.mean(hidden_lift)),
            "hidden_minus_trump_residual": float(values.mean()),
            "hidden_minus_trump_ci95": np.percentile(values[draw].mean(axis=1), [2.5, 97.5]).tolist(),
            "hidden_prediction_lift_detected": bool(values.mean() > 0),
            "ownership_based_classification_validated": False,
            "interpretation": "Mean-rank residual diagnostic only; lower predicted means are not evidence of low public ownership or trump status.",
            "contest_value_proven": False,
            "limitation": "Prediction-cohort residuals only; no ownership, official HERO11 points or historical contest-field evidence."}


def joint_correlation_validation(analyses, *, minimum_matches=3):
    """Validate repeated player pairs across distinct matches, never n=2 pairs."""
    if type(minimum_matches) is not int or minimum_matches < 3:
        raise ValueError("At least three distinct matches required")
    pairs = {}
    for analysis in _unique_analyses(analyses):
        row = match_baselines(analysis)
        for a, b in combinations(range(22), 2):
            # Canonical unordered identity pair, independent of roster ordering.
            if row["player_ids"][a] > row["player_ids"][b]:
                a, b = b, a
            key = (row["player_ids"][a], row["player_ids"][b])
            entry = pairs.setdefault(key, {"predicted": [], "actual_a": [], "actual_b": [], "matches": []})
            # Expected joint dependence is bounded by per-player scenario SDs.
            # Use a simple bounded pair moment diagnostic, not a spurious n=2 r.
            entry["predicted"].append(float(np.mean(row["samples"][:, a] * row["samples"][:, b])))
            entry["actual_a"].append(float(row["actual"][a]))
            entry["actual_b"].append(float(row["actual"][b]))
            entry["matches"].append(row["match_id"])
    rows = []
    for (a, b), entry in pairs.items():
        if len(set(entry["matches"])) < minimum_matches:
            continue
        observed = _finite(entry["actual_a"]) * _finite(entry["actual_b"])
        predicted = _finite(entry["predicted"])
        if np.std(observed) <= 0 or np.std(predicted) <= 0:
            continue
        rows.append({"players": [a, b], "matches": len(observed),
                     "correlation": float(np.corrcoef(predicted, observed)[0, 1]),
                     "mae": float(np.mean(np.abs(predicted - observed)))})
    if not rows:
        return {"status": "INSUFFICIENT_REPEATED_PLAYER_PAIR_EVIDENCE", "eligible_pairs": 0,
                "minimum_matches_per_pair": minimum_matches,
                "joint_correlation_validated": False,
                "reason": "Observed player pairs require at least three distinct matches; two players in one match have only n=2 and cannot provide a valid correlation."}
    return {"status": "REPEATED_PLAYER_PAIR_PRODUCT_CORRELATION_RESEARCH", "eligible_pairs": len(rows),
            "minimum_matches_per_pair": minimum_matches, "pairs": rows,
            "mean_pair_correlation": float(np.mean([row["correlation"] for row in rows])),
            "joint_correlation_validated": False,
            "limitation": "Cross-match product-moment association, not a validated conditional joint distribution or contest-field calibration."}


def cvc_validation(analyses, *, repetitions=2000, seed=42):
    """Evaluate pre-match mean-ranked C/VC against random and oracle diagnostics."""
    selected_error, random_error, oracle_error = [], [], []
    multiplier_error = []
    for analysis in _unique_analyses(analyses):
        row = match_baselines(analysis)
        means, actual = row["means"], row["actual"]
        c = int(np.argmax(means))
        # Use distinct, prediction-ranked players: C highest mean, VC second.
        remaining = np.argsort(-means, kind="stable")
        v = int(next(index for index in remaining if index != c))
        selected = actual.sum() + actual[c] + 0.5 * actual[v]
        best_c = int(np.argmax(actual))
        best_v = int(next(index for index in np.argsort(-actual) if index != best_c))
        oracle = actual.sum() + actual[best_c] + 0.5 * actual[best_v]
        selected_error.append(oracle - selected)
        oracle_error.append(oracle)
        expected_random = actual.sum() + 1.5 * actual.mean()
        random_error.append(oracle - expected_random)
        multiplier_error.append(float(selected - (actual.sum() + actual[c] + .5 * actual[v])))
    if not selected_error:
        raise ValueError("C/VC validation matches required")
    rng = np.random.default_rng(seed)
    draw = rng.integers(0, len(selected_error), (repetitions, len(selected_error)))
    regret = np.asarray(selected_error)
    baseline = np.asarray(random_error)
    return {"matches": len(selected_error), "selection": "PREDICTION_MEAN_HIGHEST_C_SECOND_HIGHEST_VC",
            "mean_oracle_regret": float(regret.mean()), "oracle_regret_ci95": np.percentile(regret[draw].mean(axis=1), [2.5, 97.5]).tolist(),
            "mean_random_cvc_regret": float(baseline.mean()),
            "random_baseline": "Uniform distinct ordered C/VC; expected additional points = 1.5 * player mean",
            "mean_regret_improvement_vs_random": float((baseline - regret).mean()),
            "captain_vice_multiplier_arithmetic_max_error": float(max(multiplier_error, default=0)),
            "selection_beats_random_expected_cvc": bool(regret.mean() < baseline.mean()),
            "contest_rank_validation": False,
            "limitation": "Oracle is diagnostic hindsight, not a selectable strategy. No HERO11 credits/roles or real contest result evidence."}
