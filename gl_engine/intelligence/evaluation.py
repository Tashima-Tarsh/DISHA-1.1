"""Evaluation helpers for clustered delivery-outcome uncertainty.

These calculations never fit a model or select a candidate. A bootstrap interval is
uncertainty over observed matches, not a proof of future generalization.
"""
import numpy as np


def match_bootstrap_log_loss(probabilities, labels, matches, baseline_probabilities, *, seed=42, repetitions=2000):
    """Compare candidate and baseline loss while resampling whole matches.

    Matches may contain different numbers of deliveries. Each replicate retains every
    delivery in its sampled matches, preserving the within-match dependence structure.
    """
    probabilities = np.asarray(probabilities, dtype=float)
    baseline_probabilities = np.asarray(baseline_probabilities, dtype=float)
    labels = np.asarray(labels, dtype=int)
    matches = np.asarray(matches, dtype=object)
    if probabilities.ndim != 2 or baseline_probabilities.shape != probabilities.shape:
        raise ValueError("Probability matrices must have identical two-dimensional shapes")
    if len(probabilities) != len(labels) or len(labels) != len(matches) or not len(labels):
        raise ValueError("Every delivery requires a label and match identity")
    if len(np.unique(matches)) < 2 or np.any(labels < 0) or np.any(labels >= probabilities.shape[1]):
        raise ValueError("At least two matches and valid outcome labels are required")
    if not np.isfinite(probabilities).all() or not np.isfinite(baseline_probabilities).all():
        raise ValueError("Probabilities must be finite")
    if np.any(probabilities < 0) or np.any(baseline_probabilities < 0):
        raise ValueError("Probabilities must be nonnegative")
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("Seed must be a nonnegative 32-bit integer")
    if type(repetitions) is not int or not 1 <= repetitions <= 10000:
        raise ValueError("Repetitions must be between 1 and 10000")
    rows = np.arange(len(labels))
    candidate_losses = -np.log(np.clip(probabilities[rows, labels], 1e-15, 1.0))
    baseline_losses = -np.log(np.clip(baseline_probabilities[rows, labels], 1e-15, 1.0))
    unique, indices = np.unique(matches, return_inverse=True)
    loss_delta = np.zeros(len(unique), dtype=float)
    for group in range(len(unique)):
        selected = indices == group
        loss_delta[group] = np.sum(candidate_losses[selected] - baseline_losses[selected])
    rng = np.random.default_rng(seed)
    samples = np.empty(repetitions, dtype=float)
    for index in range(repetitions):
        samples[index] = np.sum(rng.choice(loss_delta, len(loss_delta), replace=True)) / len(labels)
    return {
        "repetitions": repetitions,
        "seed": seed,
        "cluster_unit": "match_id",
        "match_count": len(unique),
        "delivery_count": len(labels),
        "mean_delta_log_loss": float(np.sum(loss_delta) / len(labels)),
        "ci95": [float(np.quantile(samples, .025)), float(np.quantile(samples, .975))],
        "bootstrap_fraction_improved": float(np.mean(samples < 0)),
        "scope": "Observed-match bootstrap; not a guarantee of future generalization",
    }
