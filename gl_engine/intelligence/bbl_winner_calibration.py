"""Chronological BBL winner calibration, independent of score predictions.

Calibration methods are selected on a separate chronological calibration set.
Raw, Platt and isotonic are candidates, not automatic improvements. The original
team-total and player distributions are never modified by this module.
"""
import math

import numpy as np
from scipy.optimize import minimize
from sklearn.isotonic import IsotonicRegression

OUTCOMES = ("A", "B", "TIE")


def _simplex(values):
    p = np.asarray(values, dtype=float)
    if p.shape != (3,) or not np.isfinite(p).all() or (p < 0).any() or p.sum() <= 0:
        raise ValueError("Invalid three-outcome winner probabilities")
    return p / p.sum()


def fit_raw(rows):
    return {"method": "raw"}


def apply_raw(rows, artifact):
    return np.asarray([_simplex(row["probabilities"]) for row in rows])


def fit_platt(rows):
    probabilities = apply_raw(rows, fit_raw(rows))
    labels = np.asarray([OUTCOMES.index(row["winner"]) for row in rows], dtype=int)
    x = np.log(np.clip(probabilities, 1e-12, 1.0))
    y = np.eye(3)[labels]
    def objective(theta):
        weights = theta[:9].reshape(3, 3)
        bias = theta[9:]
        logits = x @ weights.T + bias
        logits -= logits.max(axis=1, keepdims=True)
        p = np.exp(logits)
        p /= p.sum(axis=1, keepdims=True)
        loss = -np.log(np.clip(p[np.arange(len(y)), labels], 1e-15, 1)).mean()
        penalty = 1e-4 * np.square(weights).sum()
        return loss + penalty
    fit = minimize(objective, np.r_[np.eye(3).ravel(), np.zeros(3)], method="L-BFGS-B",
                   options={"maxiter": 1000, "ftol": 1e-12})
    if not fit.success or not np.isfinite(fit.fun):
        raise ValueError("Platt calibration failed")
    return {"method": "platt", "weights": fit.x[:9].reshape(3, 3).tolist(),
            "bias": fit.x[9:].tolist(), "regularization": 1e-4}


def apply_platt(rows, artifact):
    x = np.log(np.clip(apply_raw(rows, fit_raw(rows)), 1e-12, 1.0))
    logits = x @ np.asarray(artifact["weights"]).T + np.asarray(artifact["bias"])
    logits -= logits.max(axis=1, keepdims=True)
    p = np.exp(logits)
    return p / p.sum(axis=1, keepdims=True)


def fit_isotonic(rows, *, minimum=40):
    if len(rows) < minimum:
        raise ValueError("Insufficient chronological calibration for isotonic")
    probabilities = apply_raw(rows, fit_raw(rows))
    labels = np.asarray([OUTCOMES.index(row["winner"]) for row in rows], dtype=int)
    models = []
    for outcome in range(3):
        model = IsotonicRegression(y_min=1e-6, y_max=1 - 1e-6, out_of_bounds="clip")
        model.fit(probabilities[:, outcome], (labels == outcome).astype(float))
        models.append({"x_thresholds": model.X_thresholds_.tolist(),
                       "y_thresholds": model.y_thresholds_.tolist()})
    return {"method": "isotonic", "models": models, "minimum_calibration_matches": minimum}


def apply_isotonic(rows, artifact):
    probabilities = apply_raw(rows, fit_raw(rows))
    calibrated = np.empty_like(probabilities)
    for outcome, model in enumerate(artifact["models"]):
        calibrated[:, outcome] = np.interp(probabilities[:, outcome],
                                            model["x_thresholds"], model["y_thresholds"])
    return np.asarray([_simplex(row) for row in calibrated])


FIT = {"raw": fit_raw, "platt": fit_platt, "isotonic": fit_isotonic}
APPLY = {"raw": apply_raw, "platt": apply_platt, "isotonic": apply_isotonic}


def metrics(rows, probabilities):
    if len(rows) != len(probabilities) or not rows:
        raise ValueError("Aligned winner predictions and outcomes required")
    probabilities = np.asarray([_simplex(row) for row in probabilities])
    labels = np.asarray([OUTCOMES.index(row["winner"]) for row in rows], dtype=int)
    one_hot = np.eye(3)[labels]
    losses = -np.log(np.clip(probabilities[np.arange(len(rows)), labels], 1e-15, 1))
    briers = np.square(probabilities - one_hot).sum(axis=1)
    calibration_error = 0.0
    nonempty_bins = 0
    for outcome in range(3):
        for lower in np.arange(0, 1, 0.1):
            chosen = (probabilities[:, outcome] >= lower) & (probabilities[:, outcome] < lower + 0.1)
            if chosen.any():
                calibration_error += chosen.sum() * abs(probabilities[chosen, outcome].mean() - one_hot[chosen, outcome].mean())
                nonempty_bins += 1
    return {"matches": len(rows), "log_loss": float(losses.mean()), "brier": float(briers.mean()),
            "expected_calibration_error": float(calibration_error / len(rows)),
            "nonempty_reliability_bins": nonempty_bins}


def paired_uncertainty(rows, probabilities, incumbent_probabilities, *, seed=42, repetitions=2000):
    ids = [row["match_id"] for row in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate match IDs")
    candidate = metrics(rows, probabilities)
    incumbent = metrics(rows, incumbent_probabilities)
    labels = np.asarray([OUTCOMES.index(row["winner"]) for row in rows], dtype=int)
    candidate = np.asarray(probabilities)
    incumbent = np.asarray(incumbent_probabilities)
    delta_loss = (-np.log(np.clip(candidate[np.arange(len(rows)), labels], 1e-15, 1))
                  + np.log(np.clip(incumbent[np.arange(len(rows)), labels], 1e-15, 1)))
    y = np.eye(3)[labels]
    delta_brier = np.square(candidate - y).sum(axis=1) - np.square(incumbent - y).sum(axis=1)
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(rows), size=(repetitions, len(rows)))
    return {"log_loss_difference_ci95": np.percentile(delta_loss[indices].mean(axis=1), [2.5, 97.5]).tolist(),
            "brier_difference_ci95": np.percentile(delta_brier[indices].mean(axis=1), [2.5, 97.5]).tolist(),
            "seed": seed, "repetitions": repetitions, "cluster_unit": "match_id"}


def select_calibrator(calibration_rows, development_rows, *, minimum_calibration=40):
    """Select without touching confirmation; raw is retained unless both scores improve."""
    if not calibration_rows or not development_rows:
        raise ValueError("Separate calibration and development rows required")
    if {row["match_id"] for row in calibration_rows} & {row["match_id"] for row in development_rows}:
        raise ValueError("Calibration and development overlap")
    candidates = {}
    for method in ("raw", "platt", "isotonic"):
        try:
            artifact = FIT[method](calibration_rows)
            calibration_metrics = metrics(calibration_rows, APPLY[method](calibration_rows, artifact))
            development_metrics = metrics(development_rows, APPLY[method](development_rows, artifact))
            candidates[method] = {"artifact": artifact, "calibration": calibration_metrics,
                                  "development": development_metrics}
        except ValueError as exc:
            candidates[method] = {"status": "INSUFFICIENT_OR_FAILED", "reason": str(exc)}
    raw = candidates["raw"]["development"]
    qualified = [method for method in ("platt", "isotonic")
                 if method in candidates and "development" in candidates[method]
                 and candidates[method]["development"]["log_loss"] < raw["log_loss"]
                 and candidates[method]["development"]["brier"] < raw["brier"]
                 and candidates[method]["development"]["expected_calibration_error"] < raw["expected_calibration_error"]
                 and candidates[method]["development"]["nonempty_reliability_bins"] >= 4
                 and len(calibration_rows) >= minimum_calibration]
    # Only calibration-set scores determine which qualified method is frozen.
    selected = min(qualified, key=lambda method: candidates[method]["calibration"]["log_loss"]) if qualified else "raw"
    return selected, candidates, {"minimum_calibration_matches": minimum_calibration,
            "requires_development_log_loss_brier_ece_better_than_raw": True,
            "minimum_nonempty_reliability_bins": 4,
            "selection_metric": "CALIBRATION_LOG_LOSS_ONLY_AFTER_DEVELOPMENT_GATES"}
