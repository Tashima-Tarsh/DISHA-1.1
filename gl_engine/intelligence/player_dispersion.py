"""Development-only player-fantasy interval dispersion calibration.

Mean forecasts are unchanged. A global median-bias and robust interval scale
are fitted on chronological training matches only. The caller must retain the
raw joint samples; calibrated intervals are not a new joint distribution.
"""
import json
from pathlib import Path

import numpy as np

VERSION = "disha.player-dispersion.artifact.v1"
STATUS = "DEVELOPMENT_ONLY_NOT_INDEPENDENT"


def _arrays(samples, player_ids, observed):
    samples = np.asarray(samples, dtype=float)
    observed = np.asarray(observed, dtype=float)
    if samples.ndim != 2 or samples.shape[1] != len(player_ids) or len(set(player_ids)) != len(player_ids):
        raise ValueError("Invalid joint samples")
    if observed.shape != (len(player_ids),) or not np.isfinite(samples).all() or not np.isfinite(observed).all():
        raise ValueError("Observed points must align and be finite")
    return samples, observed


def fit(samples_by_match, ids_by_match, observed_by_match, *, minimum_width=1.0, method="scale"):
    if not (len(samples_by_match) == len(ids_by_match) == len(observed_by_match)) or len(samples_by_match) < 2:
        raise ValueError("At least two aligned training matches required")
    if not isinstance(minimum_width, (int, float)) or not np.isfinite(minimum_width) or minimum_width <= 0:
        raise ValueError("Positive finite minimum width required")
    biases, normalized = [], []
    for samples, ids, observed in zip(samples_by_match, ids_by_match, observed_by_match):
        samples, observed = _arrays(samples, ids, observed)
        median = np.median(samples, axis=0)
        q10, q90 = np.quantile(samples, [.1, .9], axis=0)
        width = np.maximum((q90 - q10) / 2, minimum_width)
        biases.extend((observed - median).tolist())
        normalized.extend(((observed - median) / width).tolist())
    if method not in ("scale", "additive"):
        raise ValueError("Unknown dispersion method")
    bias = float(np.median(biases))
    if method == "scale":
        low, high = np.quantile(np.asarray(normalized), [.1, .9])
    else:
        residuals = np.asarray(biases)
        low, high = np.quantile(residuals, [.1, .9])
    if not low <= high:
        raise ValueError("Invalid calibration residuals")
    return {
        "version": VERSION, "status": STATUS,
        "method": "MEDIAN_BIAS_AND_POOLED_80_PERCENT_RESIDUAL_SCALE" if method == "scale" else "POOLED_80_PERCENT_ADDITIVE_RESIDUAL",
        "median_bias": bias, "lower_ratio": float(low), "upper_ratio": float(high),
        "minimum_width": float(minimum_width),
        "training_matches": len(samples_by_match),
        "mean_forecast_unchanged": True,
        "joint_samples_reconstructed": False,
        "independent_confirmation": False,
        "predictive_validation": False,
    }


def apply(samples, player_ids, artifact):
    if artifact.get("version") != VERSION or artifact.get("status") != STATUS:
        raise ValueError("Unsupported dispersion artifact")
    samples = np.asarray(samples, dtype=float)
    if samples.ndim != 2 or samples.shape[1] != len(player_ids):
        raise ValueError("Invalid joint samples")
    if not np.isfinite(samples).all():
        raise ValueError("Nonfinite joint samples")
    median = np.median(samples, axis=0)
    mean = np.mean(samples, axis=0)
    q10, q50, q90 = np.quantile(samples, [.1, .5, .9], axis=0)
    width = np.maximum((q90 - q10) / 2, artifact["minimum_width"])
    center = median + artifact["median_bias"]
    if artifact["method"] == "MEDIAN_BIAS_AND_POOLED_80_PERCENT_RESIDUAL_SCALE":
        lower = center + artifact["lower_ratio"] * width
        upper = center + artifact["upper_ratio"] * width
    elif artifact["method"] == "POOLED_80_PERCENT_ADDITIVE_RESIDUAL":
        lower = median + artifact["lower_ratio"]
        upper = median + artifact["upper_ratio"]
    else:
        raise ValueError("Unsupported dispersion method")
    return {pid: {"mean": float(mean[i]), "median": float(median[i]),
                  "raw_p10": float(q10[i]), "raw_p50": float(q50[i]), "raw_p90": float(q90[i]),
                  "calibrated_p10": float(lower[i]), "calibrated_p90": float(upper[i]),
                  "calibrated_center": float(center[i])}
            for i, pid in enumerate(player_ids)}


def coverage(intervals, observed):
    observed = np.asarray(observed, dtype=float)
    lower = np.asarray([x[0] for x in intervals], dtype=float)
    upper = np.asarray([x[1] for x in intervals], dtype=float)
    if observed.shape != lower.shape or lower.shape != upper.shape:
        raise ValueError("Interval/observed shape mismatch")
    return float(np.mean((observed >= lower) & (observed <= upper)))


def save(path, artifact):
    Path(path).write_text(json.dumps(artifact, indent=2, allow_nan=False))
