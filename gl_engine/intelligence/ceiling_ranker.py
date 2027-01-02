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
from typing import Sequence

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
_WS_CAL_CACHE: dict | None = None


def load_winning_score_calibration() -> dict:
    """Load packaged 4-cohort (868 Cricsheet matches) winning-score & BBL role-bias artifact."""
    import json
    from pathlib import Path

    global _WS_CAL_CACHE
    if _WS_CAL_CACHE is None:
        p = Path(__file__).resolve().parent.parent / "data" / "winning_score_cvc_calibration_all4.json"
        _WS_CAL_CACHE = json.loads(p.read_text(encoding="utf-8"))
    return _WS_CAL_CACHE


def predict_dream_team_winning_score(
    cohort: str,
    *,
    expected_total_runs: float | None = None,
    expected_total_wickets: float | None = None,
) -> dict:
    """Predict Dream Team winning score (incl. C=2x, VC=1.5x, real fielding) for T20 or ODI.

    Fixes the ~220-295 pt systematic under-prediction caused by omitting the C/VC
    multiplier bonus. Verified on 262 strictly held-out future matches across
    ``BBL``, ``FEMALE_T20_FM``, ``MALE_ODI``, and ``FEMALE_ODI``.
    """
    data = load_winning_score_calibration()
    key = str(cohort).upper()
    if key not in data["cohorts"]:
        raise ValueError(f"Unsupported cohort {cohort!r}; expected one of {sorted(data['cohorts'])}")
    c = data["cohorts"][key]
    if expected_total_runs is not None and expected_total_wickets is not None:
        coef = c["env_coef"]
        pred = (
            float(coef["runs"]) * float(expected_total_runs)
            + float(coef["wickets"]) * float(expected_total_wickets)
            + float(coef["intercept"])
        )
        mode = "RUNS_WICKETS_ENV"
        mae = float(c["fixed_env_mae"])
        lo_off, hi_off = c.get("env_resid_p10_p90", [-mae * 1.6, mae * 1.6])
        cov = c.get("fixed_env_p10_p90_cov")
    else:
        pred = float(c["train_dt_mean"])
        mode = "GLOBAL_TRAIN_MEAN"
        mae = float(c["fixed_global_mean_mae"])
        lo_off, hi_off = c.get("global_resid_p10_p90", [-mae * 1.6, mae * 1.6])
        cov = c.get("fixed_global_mean_p10_p90_cov")
    return {
        "cohort": key,
        "mode": mode,
        "predicted_dt_score": round(pred, 1),
        "p10_p90": [round(pred + float(lo_off), 1), round(pred + float(hi_off), 1)],
        "heldout_mae": mae,
        "heldout_p10_p90_cov": cov,
        "source_matches": int(c["matches_total"]),
    }


def apply_role_bias_calibration(
    player_scores: np.ndarray,
    roles: Sequence[str],
    *,
    cohort: str = "BBL",
) -> np.ndarray:
    """Apply empirical additive per-role bias correction (removes -141.5 pt/match BBL skew).

    Derived from the 21-match (462 player-eval) BBL T20 audit where the raw
    simulator under-predicted BAT by -10.08 pts, BOWL by -5.56 pts, and AR by -4.30 pts.
    Returns a corrected copy without mutating ``player_scores``.
    """
    arr = np.asarray(player_scores, dtype=float).copy()
    if arr.shape[-1] != len(roles):
        raise ValueError("roles length must match last dimension of player_scores")
    if str(cohort).upper() != "BBL":
        return arr
    data = load_winning_score_calibration()
    corr = data["bbl_21match_role_bias_audit"]["recommended_role_additive_correction"]
    offsets = np.array(
        [float(corr.get("BAT" if str(r).upper() == "WK" else str(r).upper(), 0.0)) for r in roles],
        dtype=float,
    )
    arr = arr + offsets
    return arr
