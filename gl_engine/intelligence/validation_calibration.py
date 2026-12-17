"""Chronological multiclass validation and post-hoc temperature calibration.

The base artifact remains immutable. Calibration is fitted only on the calibration
partition and evaluated once on the subsequent confirmation partition.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.special import logsumexp


def multiclass_metrics(probabilities, labels, *, bins=10):
    p = np.asarray(probabilities, dtype=float)
    y = np.asarray(labels, dtype=int)
    if p.ndim != 2 or len(p) != len(y) or not len(y) or not np.isfinite(p).all():
        raise ValueError("Finite probability matrix and matching labels required")
    if (p < 0).any() or not np.allclose(p.sum(axis=1), 1, atol=1e-6):
        raise ValueError("Rows must be normalized probability distributions")
    if (y < 0).any() or (y >= p.shape[1]).any():
        raise ValueError("Invalid class label")
    eye = np.eye(p.shape[1])[y]
    brier = np.square(p - eye).sum(axis=1).mean()
    log_loss = -np.log(np.clip(p[np.arange(len(y)), y], 1e-15, 1)).mean()
    confidence = p.max(axis=1)
    correctness = p.argmax(axis=1) == y
    ece = 0.0
    reliability = []
    for index in range(bins):
        low, high = index / bins, (index + 1) / bins
        mask = (confidence >= low) & (confidence <= high if index == bins - 1 else confidence < high)
        if mask.any():
            acc, conf = float(correctness[mask].mean()), float(confidence[mask].mean())
            weight = mask.mean()
            ece += weight * abs(acc - conf)
            reliability.append({"lower": low, "upper": high, "count": int(mask.sum()),
                                "accuracy": acc, "confidence": conf, "gap": abs(acc - conf)})
    per_class = []
    for klass in range(p.shape[1]):
        actual = y == klass
        per_class.append({"class_index": klass, "observations": int(actual.sum()),
                          "mean_predicted_probability": float(p[:, klass].mean()),
                          "observed_frequency": float(actual.mean())})
    return {"log_loss": float(log_loss), "brier": float(brier),
            "expected_calibration_error": float(ece), "reliability_bins": reliability,
            "per_class": per_class, "observations": len(y)}


def temperature_scale(logits, labels, *, initial=1.0, max_iterations=100):
    """Fit scalar temperature on a calibration partition without changing the model."""
    z = np.asarray(logits, dtype=float)
    y = np.asarray(labels, dtype=int)
    if z.ndim != 2 or len(z) != len(y) or not len(y) or not np.isfinite(z).all():
        raise ValueError("Finite logit matrix required")
    temperature = float(initial)
    for _ in range(max_iterations):
        scaled = z / temperature
        probabilities = np.exp(scaled - logsumexp(scaled, axis=1, keepdims=True))
        nll = -np.log(np.clip(probabilities[np.arange(len(y)), y], 1e-15, 1)).mean()
        gradient = ((probabilities - np.eye(z.shape[1])[y]) * z).sum() / len(y)
        next_temperature = temperature - gradient * 1e-3
        if not np.isfinite(next_temperature) or next_temperature <= 0:
            break
        next_scaled = z / next_temperature
        next_p = np.exp(next_scaled - logsumexp(next_scaled, axis=1, keepdims=True))
        next_nll = -np.log(np.clip(next_p[np.arange(len(y)), y], 1e-15, 1)).mean()
        if next_nll > nll:
            break
        temperature = next_temperature
        if abs(next_nll - nll) < 1e-9:
            break
    probabilities = np.exp(z / temperature - logsumexp(z / temperature, axis=1, keepdims=True))
    return temperature, probabilities


def walk_forward_validation(model_predict, partitions, *, bins=10):
    """Evaluate a frozen model on chronological partitions without future fitting."""
    names = ("TRAIN", "CALIBRATION", "DEVELOPMENT", "CONFIRMATION")
    if set(partitions) != set(names):
        raise ValueError("Exact chronological partitions required")
    previous = None
    for name in names:
        partition = partitions[name]
        if partition["end"] <= partition["start"] or (previous is not None and partition["start"] < previous):
            raise ValueError("Partitions must be chronological and disjoint")
        previous = partition["end"]
    raw = {}
    for name in names[1:]:
        raw[name] = model_predict(partitions[name]["logits"], partitions[name]["labels"], name)
    temperature, calibrated = temperature_scale(raw["CALIBRATION"]["logits"], raw["CALIBRATION"]["labels"])
    uncalibrated_metrics = {}
    calibrated_metrics = {}
    for name in names[1:]:
        logits = raw[name]["logits"]
        labels = raw[name]["labels"]
        base_p = np.exp(logits - logsumexp(logits, axis=1, keepdims=True))
        uncalibrated_metrics[name] = multiclass_metrics(base_p, labels, bins=bins)
        scaled = logits / temperature
        calibrated_metrics[name] = multiclass_metrics(np.exp(scaled - logsumexp(scaled, axis=1, keepdims=True)), labels, bins=bins)
    return {"status": "CHRONOLOGICAL_VALIDATION_NOT_PRODUCTION_PROMOTION",
            "temperature": temperature, "uncalibrated": uncalibrated_metrics,
            "calibrated": calibrated_metrics, "partitions": {name: {k: partitions[name][k] for k in ("start", "end")} for name in names},
            "calibration_fitted_partition": "CALIBRATION", "confirmation_evaluated_once": "CONFIRMATION",
            "base_artifact_mutated": False, "promotion": False}


def evidence_digest(document):
    return hashlib.sha256(json.dumps(document, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def save_evidence(document, output):
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(document)
    payload["evidence_sha256"] = evidence_digest(document)
    output.open("x").write(json.dumps(payload, indent=2, allow_nan=False) + "\n")
    return payload
