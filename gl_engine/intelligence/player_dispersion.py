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


def load(path, *, expected_sha256):
    import hashlib
    import re
    if not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise ValueError("Player dispersion expected SHA-256 is required")
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Player dispersion digest mismatch")
    artifact = json.loads(raw)
    if artifact.get("version") != VERSION or artifact.get("status") != STATUS:
        raise ValueError("Unsupported player dispersion artifact")
    if artifact.get("method") != "POOLED_80_PERCENT_ADDITIVE_RESIDUAL":
        raise ValueError("Only additive residual dispersion is accepted")
    for field in ("median_bias", "lower_ratio", "upper_ratio", "minimum_width"):
        if type(artifact.get(field)) not in (int, float) or not np.isfinite(artifact[field]):
            raise ValueError("Invalid player dispersion parameter")
    if artifact["minimum_width"] <= 0 or not artifact["lower_ratio"] <= artifact["upper_ratio"]:
        raise ValueError("Invalid player dispersion interval")
    if artifact.get("mean_forecast_unchanged") is not True or artifact.get("joint_samples_reconstructed") is not False:
        raise ValueError("Player dispersion must preserve forecasts and samples")
    if artifact.get("confirmation_cohort_used") is not False:
        raise ValueError("Player dispersion must exclude confirmation cohort")
    if not isinstance(artifact.get("source_report_sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", artifact["source_report_sha256"]):
        raise ValueError("Player dispersion source report digest required")
    if not isinstance(artifact.get("training_matches"), int) or artifact["training_matches"] < 2:
        raise ValueError("Player dispersion training cohort required")
    artifact["sha256"] = hashlib.sha256(raw).hexdigest()
    return artifact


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
