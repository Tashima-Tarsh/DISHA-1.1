"""Recency-weighted ceiling distribution estimator (no hardcoded names/venues).

Fixes the two core failure modes exposed by the 15-match blind BBL Rs49 audit:
1. Career-mean projections rank explosive boom players outside the Top 10
   (8/15 real R1 captains were ranked #11..#21 by career mean).
2. Using only a single league archive leaves cross-league players with <5
   observed matches badly under-informed.

Every function requires strictly pre-cutoff match records (``date < cutoff``)
and never peeks at the target match outcome or contest ranks.
"""
from __future__ import annotations

import math
from typing import Mapping, Sequence

import numpy as np


def recency_weights(days_ago: Sequence[float], *, half_life_days: float = 180.0) -> np.ndarray:
    """Exponential recency weights with a positive half-life (default 180 days)."""
    if half_life_days <= 0:
        raise ValueError("half_life_days must be > 0")
    ages = np.asarray(days_ago, dtype=float)
    if ages.ndim != 1 or not len(ages):
        raise ValueError("days_ago must be a non-empty 1D sequence")
    if not np.isfinite(ages).all() or np.any(ages < 0):
        raise ValueError("days_ago must be finite and >= 0 (no future leakage)")
    w = np.power(0.5, ages / float(half_life_days))
    total = float(w.sum())
    if total <= 0:
        raise ValueError("recency weights sum must be > 0")
    return w / total


def weighted_quantile(values: Sequence[float], weights: Sequence[float], q: float) -> float:
    """Compute weighted quantile ``q`` in [0, 1] without discarding tail spikes."""
    if not (0.0 <= float(q) <= 1.0):
        raise ValueError("q must be in [0, 1]")
    v = np.asarray(values, dtype=float)
    w = np.asarray(weights, dtype=float)
    if v.ndim != 1 or v.shape != w.shape or not len(v):
        raise ValueError("values and weights must be non-empty 1D sequences of equal length")
    if not np.isfinite(v).all() or not np.isfinite(w).all() or np.any(w < 0) or float(w.sum()) <= 0:
        raise ValueError("values must be finite and weights must be non-negative with positive sum")
    order = np.argsort(v)
    vs = v[order]
    ws = w[order]
    cdf = np.cumsum(ws) / float(ws.sum())
    return float(np.interp(float(q), cdf, vs))


def summarize_player_ceiling(
    match_points: Sequence[float],
    days_ago: Sequence[float],
    *,
    half_life_days: float = 180.0,
    boom_threshold: float = 80.0,
    prior_mean: float = 35.0,
    prior_std: float = 28.0,
    prior_strength: float = 3.0,
) -> dict[str, float | int]:
    """Return recency-weighted ceiling summary shrunk gently for tiny samples.

    Produces ``mean``, ``std``, ``p90``, ``p95``, ``max``, ``boom_rate`` and
    ``ceiling_score = 0.50*p95 + 0.35*p90 + 0.15*max`` so high-variance match
    winners stay visible even when their career average is modest.
    """
    n = len(match_points)
    if n != len(days_ago):
        raise ValueError("match_points and days_ago must have equal length")
    if prior_strength < 0:
        raise ValueError("prior_strength must be >= 0")
    if n == 0:
        p90 = prior_mean + 1.2816 * prior_std
        p95 = prior_mean + 1.6449 * prior_std
        mx = prior_mean + 2.2 * prior_std
        return {
            "n_matches": 0,
            "mean": round(prior_mean, 2),
            "std": round(prior_std, 2),
            "p90": round(p90, 2),
            "p95": round(p95, 2),
            "max": round(mx, 2),
            "boom_rate": 0.0,
            "ceiling_score": round(0.50 * p95 + 0.35 * p90 + 0.15 * mx, 2),
            "balanced_score": round(0.50 * prior_mean + 0.35 * p90 + 0.15 * p95, 2),
        }

    pts = np.asarray(match_points, dtype=float)
    if not np.isfinite(pts).all():
        raise ValueError("match_points must be finite")
    w = recency_weights(days_ago, half_life_days=half_life_days)
    raw_mean = float(np.sum(w * pts))
    raw_var = float(np.sum(w * np.square(pts - raw_mean)))
    raw_std = math.sqrt(max(0.0, raw_var))
    shrink = float(n) / (float(n) + float(prior_strength))
    mean = shrink * raw_mean + (1.0 - shrink) * float(prior_mean)
    std = shrink * raw_std + (1.0 - shrink) * float(prior_std)

    if n >= 5:
        p90 = weighted_quantile(pts, w, 0.90)
        p95 = weighted_quantile(pts, w, 0.95)
    else:
        # Small sample: blend observed max/mean with shrunk variance tail so debutants aren't crushed
        p90 = max(weighted_quantile(pts, w, 0.90), mean + 1.15 * std)
        p95 = max(weighted_quantile(pts, w, 0.95), mean + 1.50 * std)
    mx = max(float(pts.max()), p95)
    boom_rate = float(np.sum(w * (pts >= float(boom_threshold))))
    ceiling_score = 0.50 * p95 + 0.35 * p90 + 0.15 * mx
    balanced_score = 0.50 * mean + 0.35 * p90 + 0.15 * p95
    return {
        "n_matches": int(n),
        "mean": round(mean, 2),
        "std": round(std, 2),
        "p90": round(p90, 2),
        "p95": round(p95, 2),
        "max": round(mx, 2),
        "boom_rate": round(boom_rate, 4),
        "ceiling_score": round(ceiling_score, 2),
        "balanced_score": round(balanced_score, 2),
    }


def recent_bowler_overs_guard(
    recent_overs: Sequence[float],
    *,
    min_mean_overs: float = 3.0,
    min_window: int = 3,
) -> dict[str, object]:
    """Flag pure-bowler captain candidates whose recent bowling workload is <3.0 ov.

    Prevents the 3/15 blind-backtest error where career avg_ov allowed a bowler
    who bowled <3 overs on match day to be captained.
    """
    vals = [float(v) for v in recent_overs]
    if any(not math.isfinite(v) or v < 0 for v in vals):
        raise ValueError("recent_overs must be finite and >= 0")
    if not vals:
        return {"passed": True, "recent_mean_overs": None, "sample_matches": 0, "reason": None}
    window = vals[-max(1, int(min_window)):]
    mean_ov = sum(window) / len(window)
    passed = mean_ov >= float(min_mean_overs)
    return {
        "passed": passed,
        "recent_mean_overs": round(mean_ov, 2),
        "sample_matches": len(window),
        "reason": None if passed else f"RECENT_BOWLER_OVERS_LOW:{mean_ov:.2f}<{float(min_mean_overs):.1f}",
    }


def chalk_balance_adjustment(avg_sel_pct: float, *, target_cap_pct: float = 64.0) -> float:
    """Gentle penalty when XI average selection exceeds 64% (fixes 7/15 over-chalk bias)."""
    s = float(avg_sel_pct)
    if s <= 1.0:
        s *= 100.0
    if s <= float(target_cap_pct):
        return 0.0
    excess = s - float(target_cap_pct)
    return -round(min(30.0, 2.0 * excess), 2)


def validate_strict_pre_cutoff(record_dates: Sequence[str], cutoff_date: str) -> None:
    """Fail closed if any history record date is on or after ``cutoff_date``."""
    cut = str(cutoff_date)
    bad = [d for d in record_dates if str(d) >= cut]
    if bad:
        raise ValueError(f"Future leakage detected against cutoff {cut}: {bad[:3]}")
