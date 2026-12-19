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


def load(path, *, expected_sha256, expected_source_report_sha256, fixture_date):
    import hashlib
    import re
    from datetime import date
    if not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise ValueError("Match calibration expected SHA-256 is required")
    if not isinstance(expected_source_report_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_source_report_sha256):
        raise ValueError("Match calibration source report SHA-256 is required")
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Match calibration digest mismatch")
    artifact = json.loads(raw)
    if artifact.get("version") != VERSION or artifact.get("status") != STATUS:
        raise ValueError("Unsupported match calibration artifact")
    if artifact.get("target") not in ("team_total", "wickets"):
        raise ValueError("Unsupported match calibration target")
    if artifact.get("method") != "SCALE_POOLED_80_PERCENT_RESIDUAL":
        raise ValueError("Only scale residual calibration is accepted")
    if artifact.get("competition") != "BBL" or artifact.get("gender") != "male" or artifact.get("format") != "T20":
        raise ValueError("Match calibration cohort must be male T20 BBL")
    for field in ("median_bias", "lower_ratio", "upper_ratio", "minimum_width"):
        if type(artifact.get(field)) not in (int, float) or not np.isfinite(artifact[field]):
            raise ValueError("Invalid match calibration parameter")
    if artifact["minimum_width"] <= 0 or not artifact["lower_ratio"] <= artifact["upper_ratio"]:
        raise ValueError("Invalid match calibration interval")
    if artifact.get("mean_forecast_unchanged") is not True or artifact.get("joint_distribution_calibrated") is not False:
        raise ValueError("Match calibration cannot claim joint distribution")
    if artifact.get("player_joint_samples_calibrated") is not False or artifact.get("independent_confirmation") is not False or artifact.get("predictive_validation") is not False:
        raise ValueError("Match calibration cannot claim independent validation")
    if artifact.get("source_report_sha256") != expected_source_report_sha256:
        raise ValueError("Match calibration source report mismatch")
    train_ids, test_ids = artifact.get("training_match_ids"), artifact.get("test_match_ids")
    train_dates, test_dates = artifact.get("training_dates"), artifact.get("test_dates")
    if not isinstance(train_ids, list) or not all(isinstance(x, str) and x for x in train_ids):
        raise ValueError("Match calibration training IDs required")
    if len(set(train_ids)) != len(train_ids) or len(train_ids) != artifact.get("training_matches"):
        raise ValueError("Match calibration training IDs mismatch")
    if not isinstance(test_ids, list) or set(train_ids) & set(test_ids):
        raise ValueError("Match calibration train/test IDs must be disjoint")
    if not isinstance(train_dates, list) or len(train_dates) != len(train_ids) or not isinstance(test_dates, list) or len(test_dates) != len(test_ids):
        raise ValueError("Match calibration dates required")
    if artifact.get("training_cutoff") != max(train_dates) or artifact.get("cutoff") != max(test_dates):
        raise ValueError("Match calibration cutoff mismatch")
    if max(date.fromisoformat(value) for value in train_dates) >= min(date.fromisoformat(value) for value in test_dates):
        raise ValueError("Match calibration train/test dates must be chronological")
    fixture_day = date.fromisoformat(fixture_date) if isinstance(fixture_date, str) else fixture_date
    if max(date.fromisoformat(value) for value in test_dates) >= fixture_day:
        raise ValueError("Match calibration must predate fixture")
    artifact["sha256"] = hashlib.sha256(raw).hexdigest()
    return artifact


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
    lower = min(10.0, max(0.0, float(lower))) if artifact["target"] == "wickets" else max(0.0, float(lower))
    upper = min(10.0, max(lower, float(upper))) if artifact["target"] == "wickets" else max(lower, float(upper))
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
