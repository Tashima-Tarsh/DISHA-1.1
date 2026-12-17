"""Versioned research candidate: preserve legal event accounting and match phase moments.

The legacy calibrator is intentionally unchanged for immutable evidence reproduction.
This candidate is not promoted or fitted on confirmation outcomes.
"""
from functools import lru_cache
import numpy as np
from scipy.optimize import brentq

RUNS = np.array([0., 1., 2., 3., 4., 6.])
METHOD = "bbl_phase_moment_v2"


def _tilt(base, target):
    support = base > 0
    x = RUNS[support]
    q = base[support]
    if not len(x):
        raise ValueError("No scoring support")
    # Project only onto attainable means; never invent unsupported outcomes.
    target = float(np.clip(target, x.min(), x.max()))
    out = np.zeros(6)
    if target <= x.min() + 1e-12:
        out[np.flatnonzero(support)[0]] = 1.
        return out
    if target >= x.max() - 1e-12:
        out[np.flatnonzero(support)[-1]] = 1.
        return out
    logq = np.log(q)
    def distribution(theta):
        z = logq + theta * x
        z -= z.max()
        weights = np.exp(z)
        return weights / weights.sum()
    theta = brentq(lambda t: distribution(t) @ x - target, -2048., 2048.)
    out[support] = distribution(theta)
    return out


def calibrate_moments(probabilities, *, expected_runs, wicket_rate, free_hit=False, strength=.25):
    """Blend incumbent and pre-cutoff targets in runs and wickets per legal ball.

    Wide and no-ball mass is unchanged (each contributes one run but no legal
    ball). The scoring distribution is an exponential tilt of its original
    support. Free-hit bowler wickets remain impossible. Unattainable run targets
    are projected onto the existing scoring support.
    """
    p = np.asarray(probabilities, dtype=float).copy()
    if p.shape != (9,) or not np.isfinite(p).all() or (p < 0).any() or p.sum() <= 0:
        raise ValueError("Invalid nine-event probabilities")
    if not np.isfinite([expected_runs, wicket_rate, strength]).all() or expected_runs < 0 or not 0 <= wicket_rate < 1 or not 0 <= strength <= 1:
        raise ValueError("Invalid moment targets")
    p /= p.sum()
    illegal = p[7:].sum()
    legal = p[:7].sum()
    if legal <= 0:
        raise ValueError("No legal delivery probability")
    if p[:6].sum() <= 0:
        raise ValueError("No non-wicket scoring support")
    prior_wicket = p[6] / legal
    prior_runs = (p[:6] @ RUNS + illegal) / legal
    desired_wicket = 0. if free_hit else (1 - strength) * prior_wicket + strength * wicket_rate
    desired_runs = (1 - strength) * prior_runs + strength * expected_runs
    scoring_mass = legal * (1 - desired_wicket)
    target = (legal * desired_runs - illegal) / scoring_mass
    result = p.copy()
    result[6] = legal * desired_wicket
    result[:6] = scoring_mass * _tilt(p[:6], target)
    return result


@lru_cache(maxsize=32768)
def _cached(p, runs, wickets, free_hit, strength):
    result = calibrate_moments(p, expected_runs=runs, wicket_rate=wickets,
                               free_hit=free_hit, strength=strength)
    result.flags.writeable = False
    return result


class MomentCalibratedDeliveryModel:
    """Opt-in, development-only candidate; never changes the incumbent artifact."""
    def __init__(self, incumbent, phase_targets, *, strength=.25):
        self.incumbent = incumbent
        self.phase_targets = phase_targets
        self.strength = strength
        self.match_format = incumbent.match_format
        self.artifact = incumbent.artifact
        self.index = incumbent.index

    def __call__(self, *, phase, free_hit=False, **context):
        p = self.incumbent(phase=phase, free_hit=free_hit, **context)
        target = self.phase_targets.get(phase)
        if target is None:
            return p
        return _cached(tuple(p), float(target["expected_runs"]), float(target["wicket_rate"]),
                       bool(free_hit), float(self.strength)).copy()
