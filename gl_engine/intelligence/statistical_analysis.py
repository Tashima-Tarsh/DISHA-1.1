"""Validated numerical analysis and distribution-shift diagnostics.

These describe data and model inputs. They do not establish predictive accuracy,
causality or scientific qualification.
"""
import numpy as np
from scipy.stats import ks_2samp


def _matrix(values):
    array = np.asarray(values, dtype=float)
    if array.ndim != 2 or not array.shape[0] or not array.shape[1]:
        raise ValueError("A nonempty two-dimensional numeric matrix required")
    return array


def missingness(values):
    array = _matrix(values)
    missing = ~np.isfinite(array)
    return {"rows": array.shape[0], "features": array.shape[1],
            "missing_fraction": float(missing.mean()),
            "per_feature": dict(zip([f"feature_{i}" for i in range(array.shape[1])], missing.mean(axis=0).tolist()))}


def pca_svd(values, *, components=None, tolerance=1e-12):
    """Centered PCA using SVD, with explicit explained variance and error."""
    array = _matrix(values)
    finite = np.isfinite(array).all(axis=0)
    if not finite.any():
        raise ValueError("At least one complete numeric feature required")
    centered = array[:, finite] - np.nanmean(array[:, finite], axis=0)
    if not np.isfinite(centered).all():
        raise ValueError("Nonfinite feature centering")
    u, singular, vt = np.linalg.svd(centered, full_matrices=False)
    variance = singular ** 2 / max(1, centered.shape[0] - 1)
    total = float(variance.sum())
    count = components if components is not None else len(singular)
    if type(count) is not int or not 1 <= count <= len(singular):
        raise ValueError("Invalid PCA component count")
    approx = (u[:, :count] * singular[:count]) @ vt[:count]
    return {"components": vt[:count].tolist(), "singular_values": singular.tolist(),
            "explained_variance": variance.tolist(),
            "explained_variance_ratio": (variance / total if total > tolerance else np.zeros_like(variance)).tolist(),
            "cumulative_explained_variance_ratio": np.cumsum(variance / total if total > tolerance else np.zeros_like(variance)).tolist(),
            "reconstruction_rmse": float(np.sqrt(np.mean((centered - approx) ** 2))),
            "complete_features": int(finite.sum()), "dropped_incomplete_features": int((~finite).sum()),
            "status": "DESCRIPTIVE_LINEAR_ALGEBRA_NOT_MODEL_VALIDATION"}


def ks_drift(reference, candidate, *, alpha=0.05):
    left, right = np.asarray(reference, dtype=float), np.asarray(candidate, dtype=float)
    if left.ndim != 1 or right.ndim != 1 or not len(left) or not len(right):
        raise ValueError("Nonempty one-dimensional samples required")
    if not np.isfinite(left).all() or not np.isfinite(right).all():
        raise ValueError("K-S test requires finite observations")
    if not 0 < alpha < 1:
        raise ValueError("Alpha must be between zero and one")
    result = ks_2samp(left, right, method="auto")
    return {"statistic": float(result.statistic), "p_value": float(result.pvalue),
            "alpha": alpha, "reject_equal_distribution": bool(result.pvalue < alpha),
            "n_reference": len(left), "n_candidate": len(right),
            "interpretation": "Distribution difference is not proof of performance drift"}


def population_stability_index(reference, candidate, *, bins=10):
    left, right = np.asarray(reference, dtype=float), np.asarray(candidate, dtype=float)
    if left.ndim != 1 or right.ndim != 1 or not len(left) or not len(right):
        raise ValueError("Nonempty one-dimensional samples required")
    if not np.isfinite(left).all() or not np.isfinite(right).all():
        raise ValueError("PSI requires finite observations")
    if type(bins) is not int or not 2 <= bins <= 100:
        raise ValueError("PSI bins must be 2-100")
    edges = np.unique(np.quantile(left, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        return {"psi": None, "empty_bins": True,
                "interpretation": "PSI undefined for constant or insufficiently distinct reference values"}
    edges[0], edges[-1] = -np.inf, np.inf
    ref_counts = np.histogram(left, bins=edges)[0] / len(left)
    candidate_counts = np.histogram(right, bins=edges)[0] / len(right)
    # Do not hide empty bins behind arbitrary zero probabilities.
    if (ref_counts == 0).any() or (candidate_counts == 0).any():
        return {"psi": None, "empty_bins": True,
                "interpretation": "PSI undefined with zero-probability bins; use K-S test or more data"}
    psi = float(np.sum((candidate_counts - ref_counts) * np.log(candidate_counts / ref_counts)))
    return {"psi": psi, "empty_bins": False,
            "interpretation": "PSI describes distribution shift, not model quality"}


def analysis_report(reference, candidate, *, bins=10):
    """Produce a bounded distribution report without labels or promotion claims."""
    left, right = _matrix(reference), _matrix(candidate)
    if left.shape[1] != right.shape[1]:
        raise ValueError("Reference and candidate feature counts differ")
    return {"reference_missingness": missingness(left), "candidate_missingness": missingness(right),
            "features": [ks_drift(left[:, i], right[:, i]) for i in range(left.shape[1])],
            "psi": [population_stability_index(left[:, i], right[:, i], bins=bins) for i in range(left.shape[1])],
            "status": "OBSERVED_DISTRIBUTION_DIAGNOSTIC_NOT_PREDICTIVE_VALIDATION"}
