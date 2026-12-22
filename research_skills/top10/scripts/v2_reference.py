"""Load the immutable V2 candidate and reproduce its held-out predictions."""
from pathlib import Path

import numpy as np

TARGETS = ["bat_balls", "bowl_legal_balls", "runs", "wickets", "fielding_points",
           "points_if_nonbowler", "points_if_bowler", "observed_bat_entry"]


def clip(values, fmt):
    result = values.copy()
    for index in (0, 1, 2, 3, 4):
        result[:, index] = np.maximum(0, result[:, index])
    result[:, 1] = np.minimum(24 if fmt == "T20" else 60, result[:, 1])
    result[:, 3] = np.minimum(10, result[:, 3])
    result[:, 7] = np.clip(result[:, 7], 1, 12)
    return result


def reference_predictions(frame, candidate, cohort):
    model = candidate["models"][cohort]
    names = model["feature_names"]
    X = frame[names].to_numpy(dtype=float)
    mean = np.asarray(model["scaler_mean"])
    scale = np.asarray(model["scaler_scale"])
    coef = np.asarray(model["coef"])
    intercept = np.asarray(model["intercept"])
    pure = clip(((X - mean) / scale) @ coef.T + intercept, cohort.split("_")[1])
    baseline = clip(frame[["recent10_" + target for target in TARGETS]].to_numpy(dtype=float),
                    cohort.split("_")[1])
    blend = np.asarray(model["blend_weights"])
    candidate_pred = clip(blend * pure + (1 - blend) * baseline, cohort.split("_")[1])
    return {
        "baseline": baseline,
        "candidate": candidate_pred,
        "q90": np.asarray(model["calibration_absolute_error_q90"]),
    }


def metrics(y, pred, q90=None):
    error = np.asarray(pred) - np.asarray(y)
    out = {
        "mae": float(np.abs(error).mean()),
        "rmse": float(np.sqrt(np.square(error).mean())),
        "bias": float(error.mean()),
    }
    if q90 is not None:
        width = np.broadcast_to(q90, error.shape)
        lower, upper = pred - width, pred + width
        out["coverage90"] = float(((y >= lower) & (y <= upper)).mean())
        out["interval_score"] = float((2 * width + 10 * np.maximum(lower - y, 0)
                                       + 10 * np.maximum(y - upper, 0)).mean())
    return out
