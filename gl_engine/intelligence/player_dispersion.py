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
        normalized.append((observed, median, width))
    if method not in ("scale", "additive"):
        raise ValueError("Unknown dispersion method")
    bias = float(np.median(biases))
    if method == "scale":
        residuals = np.concatenate([(observed - median - bias) / width
                                    for observed, median, width in normalized])
        low, high = np.quantile(residuals, [.1, .9])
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


def load(path, *, expected_sha256, expected_source_report_sha256, fixture_date):
    import hashlib
    import re
    from datetime import date
    if not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise ValueError("Player dispersion expected SHA-256 is required")
    if not isinstance(expected_source_report_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_source_report_sha256):
        raise ValueError("Player dispersion source report SHA-256 is required")
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Player dispersion digest mismatch")
    artifact = json.loads(raw)
    if artifact.get("version") != VERSION or artifact.get("status") != STATUS:
        raise ValueError("Unsupported player dispersion artifact")
    if artifact.get("method") != "POOLED_80_PERCENT_ADDITIVE_RESIDUAL":
        raise ValueError("Only additive residual dispersion is accepted")
    if artifact.get("competition") != "BBL" or artifact.get("gender") != "male" or artifact.get("format") != "T20":
        raise ValueError("Player dispersion cohort must be male T20 BBL")
    for field in ("median_bias", "lower_ratio", "upper_ratio", "minimum_width"):
        if type(artifact.get(field)) not in (int, float) or not np.isfinite(artifact[field]):
            raise ValueError("Invalid player dispersion parameter")
    if artifact["minimum_width"] <= 0 or not artifact["lower_ratio"] <= artifact["upper_ratio"]:
        raise ValueError("Invalid player dispersion interval")
    if artifact.get("mean_forecast_unchanged") is not True or artifact.get("joint_samples_reconstructed") is not False:
        raise ValueError("Player dispersion must preserve forecasts and samples")
    if artifact.get("confirmation_cohort_used") is not False:
        raise ValueError("Player dispersion must exclude confirmation cohort")
    if artifact.get("independent_confirmation") is not False or artifact.get("predictive_validation") is not False:
        raise ValueError("Player dispersion cannot claim independent validation")
    if artifact.get("source_report_sha256") != expected_source_report_sha256:
        raise ValueError("Player dispersion source report mismatch")
    training_ids = artifact.get("training_match_ids")
    test_ids = artifact.get("test_match_ids")
    training_dates = artifact.get("training_dates")
    if not isinstance(training_ids, list) or not all(isinstance(x, str) and x for x in training_ids):
        raise ValueError("Player dispersion training match IDs required")
    if len(set(training_ids)) != len(training_ids) or len(training_ids) != artifact.get("training_matches"):
        raise ValueError("Player dispersion training match IDs mismatch")
    if not isinstance(test_ids, list) or set(training_ids) & set(test_ids):
        raise ValueError("Player dispersion train/test identities must be disjoint")
    if not isinstance(training_dates, list) or len(training_dates) != len(training_ids):
        raise ValueError("Player dispersion training dates required")
    test_dates = artifact.get("test_dates")
    if not isinstance(test_dates, list) or len(test_dates) != len(test_ids):
        raise ValueError("Player dispersion test dates required")
    parsed_dates = [date.fromisoformat(value) for value in training_dates]
    parsed_test_dates = [date.fromisoformat(value) for value in test_dates]
    if artifact.get("training_cutoff") != max(training_dates):
        raise ValueError("Player dispersion training cutoff must equal last training date")
    if artifact.get("cutoff") != max(test_dates):
        raise ValueError("Player dispersion inference cutoff must include selection cohort")
    if max(parsed_dates) >= min(parsed_test_dates):
        raise ValueError("Player dispersion train/test dates must be chronological")
    if max(parsed_test_dates) >= (date.fromisoformat(fixture_date) if isinstance(fixture_date, str) else fixture_date):
        raise ValueError("Player dispersion must predate fixture")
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
