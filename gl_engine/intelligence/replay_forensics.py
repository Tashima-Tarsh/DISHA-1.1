"""Recompute frozen-forecast versus archived-result diagnostics without model fitting.

This module never invents missing fantasy points or converts ranks into points.
All evaluation artifacts retain source hashes and distinguish archived platform
points from dot-excluding reconstructed scores.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr


def sha256(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def finite(value) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def summarize_errors(rows: list[dict]) -> dict:
    """Summarize matched actual/predicted pairs, including a weak global baseline."""
    if not rows or any(not finite(row["predicted"]) or not finite(row["actual"]) for row in rows):
        raise ValueError("Finite matched prediction and actual points required")
    actual = np.asarray([row["actual"] for row in rows], dtype=float)
    predicted = np.asarray([row["predicted"] for row in rows], dtype=float)
    errors = predicted - actual
    baseline = np.full(len(actual), actual.mean())
    result = {
        "players": len(rows),
        "mae": float(np.abs(errors).mean()),
        "rmse": float(np.sqrt(np.square(errors).mean())),
        "bias": float(errors.mean()),
        "global_mean_baseline_mae": float(np.abs(baseline - actual).mean()),
        "spearman": float(spearmanr(predicted, actual).statistic) if len(rows) > 1 else None,
    }
    predicted_top = set(np.argsort(-predicted)[:5])
    actual_top = set(np.argsort(-actual)[:5])
    result["top5_actual_recall"] = len(predicted_top & actual_top) / min(5, len(rows))
    result["improvement_vs_global_mean"] = result["global_mean_baseline_mae"] - result["mae"]
    return result


def perfect_cvc(players: list[str], actual_points: dict[str, float], reported_points: float) -> dict:
    """Diagnostic C/VC upper bound for one unchanged XI, not a forecast claim."""
    if len(players) != 11 or len(set(players)) != 11 or not finite(reported_points):
        raise ValueError("A distinct XI and reported points required")
    if any(name not in actual_points or not finite(actual_points[name]) for name in players):
        raise ValueError("Actual points for every selected player required")
    points = [actual_points[name] for name in players]
    captain = max(range(11), key=lambda index: points[index])
    vice = max((index for index in range(11) if index != captain), key=lambda index: points[index])
    upper = sum(points) + points[captain] + 0.5 * points[vice]
    return {"reported_points": reported_points,
            "perfect_cvc_upper_bound": upper,
            "diagnostic_gain": upper - reported_points,
            "diagnostic_c": players[captain], "diagnostic_vc": players[vice]}


def rank_overlap(forecast_players: list[str], winner_players: list[str]) -> int:
    if len(forecast_players) != len(set(forecast_players)) or len(winner_players) != len(set(winner_players)):
        raise ValueError("Duplicate lineup identity")
    return len(set(forecast_players) & set(winner_players))
