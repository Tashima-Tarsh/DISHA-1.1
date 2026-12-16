"""Research-only independent match-level comparison and winner reliability.

Adapted design ideas from MIT-licensed CRIC-LAB (src/metrics.py) and
cricket-iq (src/cricketiq/models/calibrate.py). Does not fit calibrators,
touch production models, or qualify a candidate automatically.
"""
from __future__ import annotations

import math
from collections import Counter

import numpy as np

WINNERS = ("A", "B", "TIE")


def _check_probability_map(probs):
    if set(probs) != set(WINNERS):
        raise ValueError("Winner probability keys must be exactly A, B, TIE")
    values = np.asarray([probs[k] for k in WINNERS], dtype=float)
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("Winner probabilities must be finite and nonnegative")
    if not np.isclose(values.sum(), 1.0, atol=1e-8, rtol=0):
        raise ValueError("Winner probabilities must sum to one")
    return values


def _index(rows):
    result = {}
    for row in rows:
        key = str(row["match_id"])
        if key in result:
            raise ValueError("Duplicate match_id " + key)
        result[key] = row
    if not result:
        raise ValueError("No matches supplied")
    return result


def _metric(prediction, actual):
    p = _check_probability_map(prediction["winner_probabilities"])
    winner = actual["winner"]
    if winner not in WINNERS:
        raise ValueError("Invalid actual winner")
    totals = prediction["team_totals"]
    observed = actual["team_totals"]
    errors = [float(totals[k]["mean"]) - float(observed[k]) for k in ("A", "B")]
    if not np.isfinite(errors).all():
        raise ValueError("Nonfinite team total")
    y = np.array([float(k == winner) for k in WINNERS])
    return {
        "team_total_mae": float(np.mean(np.abs(errors))),
        "team_total_mse": float(np.mean(np.square(errors))),
        "winner_brier": float(np.square(p - y).sum()),
        "winner_log_loss": float(-math.log(max(float(p[WINNERS.index(winner)]), 1e-15))),
    }


def paired_match_comparison(incumbent, candidate, actuals, *, bootstrap=2000, seed=42):
    """Candidate-minus-incumbent difference on IDENTICAL fixture IDs.

    Negative differences favor the candidate. The 95% interval is a paired
    match-cluster bootstrap over match-level metric differences. Research only:
    this function does not decide statistical significance or scientific GO.
    """
    if not isinstance(bootstrap, int) or bootstrap < 100:
        raise ValueError("bootstrap must be at least 100")
    a, b, c = _index(incumbent), _index(candidate), _index(actuals)
    if set(a) != set(b) or set(a) != set(c):
        raise ValueError("All inputs must contain identical match IDs")
    ids = sorted(a)
    keys = ("team_total_mae", "team_total_mse", "winner_brier", "winner_log_loss")
    incumbent_scores = {key: [] for key in keys}
    candidate_scores = {key: [] for key in keys}
    for match_id in ids:
        x = _metric(a[match_id], c[match_id])
        y = _metric(b[match_id], c[match_id])
        for key in keys:
            incumbent_scores[key].append(x[key])
            candidate_scores[key].append(y[key])
    rng = np.random.default_rng(seed)
    draw = rng.integers(0, len(ids), size=(bootstrap, len(ids)))
    report = {}
    for key in keys:
        old = np.asarray(incumbent_scores[key])
        new = np.asarray(candidate_scores[key])
        diff = new - old
        report[key] = {
            "incumbent": float(old.mean()),
            "candidate": float(new.mean()),
            "delta": float(diff.mean()),
            "paired_delta_ci95": np.quantile(diff[draw].mean(axis=1), [0.025, 0.975]).tolist(),
        }
    return {"matches": len(ids), "match_ids": ids, "bootstrap": bootstrap,
            "seed": seed, "candidate_minus_incumbent": report,
            "status": "RESEARCH_ONLY_NOT_CERTIFIED"}


def winner_reliability(predictions, actuals, *, bins=10):
    """One-vs-rest reliability for A/B/TIE; match-level observations only."""
    if not isinstance(bins, int) or bins < 2:
        raise ValueError("bins must be >= 2")
    p, a = _index(predictions), _index(actuals)
    if set(p) != set(a):
        raise ValueError("Predictions and actuals must have identical match IDs")
    ids = sorted(p)
    probs = np.asarray([_check_probability_map(p[k]["winner_probabilities"]) for k in ids])
    labels = [a[k]["winner"] for k in ids]
    if any(label not in WINNERS for label in labels):
        raise ValueError("Invalid actual winner")
    result = {}
    for j, outcome in enumerate(WINNERS):
        labels_for_class = np.asarray([int(label == outcome) for label in labels])
        entries = []
        for idx in range(bins):
            low, high = idx / bins, (idx + 1) / bins
            mask = (probs[:, j] >= low) & ((probs[:, j] <= high) if idx == bins - 1 else (probs[:, j] < high))
            if not mask.any():
                continue
            n = int(mask.sum())
            freq = float(labels_for_class[mask].mean())
            mean_pred = float(probs[mask, j].mean())
            entries.append({"bin": idx, "n": n, "mean_predicted": mean_pred,
                            "observed_frequency": freq})
        ece = sum(item["n"] * abs(item["mean_predicted"] - item["observed_frequency"])
                  for item in entries) / len(ids)
        result[outcome] = {"ece": float(ece), "bins": entries}
    return {"matches": len(ids), "classes": result, "status": "DIAGNOSTIC_ONLY"}
