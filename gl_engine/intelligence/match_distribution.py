"""Development-only full-match interval calibration for totals and wickets.

Raw mean/median forecasts and joint samples are not modified. The calibrated
intervals are team-level post-processing, not a coherent player-level joint
model and not independently validated.
"""
import json
from pathlib import Path

import numpy as np

VERSION = "disha.match-distribution.artifact.v1"
STATUS = "DEVELOPMENT_ONLY_NOT_INDEPENDENT"


def fit(records, *, target, method="additive", minimum_width=1.0):
    if not isinstance(records, list) or len(records) < 2:
        raise ValueError("At least two training matches required")
    if target not in ("team_total", "wickets") or method not in ("additive", "scale"):
        raise ValueError("Unsupported calibration target or method")
    biases, normalized = [], []
    for record in records:
        samples = np.asarray(record["samples"], dtype=float)
        observed = record["observed"]
        if samples.ndim != 1 or len(samples) < 2 or type(observed) not in (int, float) or not np.isfinite(samples).all() or not np.isfinite(observed):
            raise ValueError("Invalid match distribution")
        median = float(np.median(samples))
        q10, q90 = np.quantile(samples, [.1, .9])
        width = max((q90 - q10) / 2, minimum_width)
        biases.append(float(observed - median))
        normalized.append((float(observed), median, float(width)))
    bias = float(np.median(biases))
    if method == "additive":
        low, high = np.quantile(np.asarray(biases), [.1, .9])
    else:
        residuals = np.asarray([(observed - median - bias) / width for observed, median, width in normalized])
        low, high = np.quantile(residuals, [.1, .9])
    if not low <= high:
        raise ValueError("Invalid calibration residuals")
    return {
        "version": VERSION, "status": STATUS, "target": target,
        "method": "ADDITIVE_POOLED_80_PERCENT_RESIDUAL" if method == "additive" else "SCALE_POOLED_80_PERCENT_RESIDUAL",
        "median_bias": bias, "lower_ratio": float(low), "upper_ratio": float(high),
        "minimum_width": float(minimum_width),
        "training_matches": len(records),
        "mean_forecast_unchanged": True,
        "joint_distribution_calibrated": False,
        "player_joint_samples_calibrated": False,
        "independent_confirmation": False,
        "predictive_validation": False,
    }


def apply(samples, artifact, *, observed=None):
    if artifact.get("version") != VERSION or artifact.get("status") != STATUS:
        raise ValueError("Unsupported match distribution artifact")
    samples = np.asarray(samples, dtype=float)
    if samples.ndim != 1 or len(samples) < 2 or not np.isfinite(samples).all():
        raise ValueError("Invalid match distribution")
    median = float(np.median(samples))
    mean = float(np.mean(samples))
    q10, q90 = np.quantile(samples, [.1, .9])
    center = median + artifact["median_bias"]
    if artifact["method"] == "ADDITIVE_POOLED_80_PERCENT_RESIDUAL":
        lower, upper = median + artifact["lower_ratio"], median + artifact["upper_ratio"]
    else:
        width = max((q90 - q10) / 2, artifact["minimum_width"])
        lower = center + artifact["lower_ratio"] * width
        upper = center + artifact["upper_ratio"] * width
    lower = max(0.0, float(lower))
    upper = max(lower, float(upper))
    if artifact["target"] == "wickets":
        upper = min(10.0, upper)
    result = {"mean": mean, "median": median, "raw_p10": float(q10), "raw_p90": float(q90),
              "calibrated_p10": lower, "calibrated_p90": upper,
              "mean_forecast_unchanged": True, "joint_distribution_calibrated": False}
    if observed is not None:
        if type(observed) not in (int, float) or not np.isfinite(observed):
            raise ValueError("Invalid observed value")
        result["raw_covered"] = bool(q10 <= observed <= q90)
        result["calibrated_covered"] = bool(lower <= observed <= upper)
    return result


def coverage(records, artifact):
    values = [apply(record["samples"], artifact, observed=record["observed"]) for record in records]
    return {
        "raw_coverage": float(np.mean([v["raw_covered"] for v in values])),
        "calibrated_coverage": float(np.mean([v["calibrated_covered"] for v in values])),
        "mean_mae": float(np.mean([abs(v["mean"] - record["observed"]) for v, record in zip(values, records)])),
        "median_mae": float(np.mean([abs(v["median"] - record["observed"]) for v, record in zip(values, records)])),
        "mean_rmse": float(np.sqrt(np.mean([(v["mean"] - record["observed"]) ** 2 for v, record in zip(values, records)]))),
        "mean_width_before": float(np.mean([v["raw_p90"] - v["raw_p10"] for v in values])),
        "mean_width_after": float(np.mean([v["calibrated_p90"] - v["calibrated_p10"] for v in values])),
    }


def save(path, artifact):
    Path(path).write_text(json.dumps(artifact, indent=2, allow_nan=False))
