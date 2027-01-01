"""Empirical BBL fielding model (catches, stumpings, indirect run-outs).

Reuses the verified contract of ``ilt20_fielding`` with per-player Empirical
Bayes catch-rate shrinkage and explicit no-guess handling for run-outs.
"""
from __future__ import annotations

from collections import Counter
from typing import Mapping, Sequence

import numpy as np


def fit_catch_rates(
    catches: Mapping[str, int],
    matches_played: Mapping[str, int],
    *,
    strength: float = 10.0,
) -> tuple[dict[str, float], float]:
    """Return shrunk per-match catch rates and the population catch rate."""
    if strength < 0:
        raise ValueError("strength must be non-negative")
    total_catches = sum(max(0, int(v)) for v in catches.values())
    total_apps = sum(max(0, int(v)) for v in matches_played.values())
    pop_rate = (total_catches / total_apps) if total_apps > 0 else 0.0
    rates: dict[str, float] = {}
    for pid, apps in matches_played.items():
        a = max(0, int(apps))
        c = max(0, int(catches.get(pid, 0)))
        rates[pid] = (c + strength * pop_rate) / (a + strength) if (a + strength) > 0 else pop_rate
    return rates, float(pop_rate)


def build_bbl_fielding_model(
    catch_rates: Mapping[str, float],
    pop_rate: float,
    *,
    rng: np.random.Generator | None = None,
):
    """Build a simulator-compatible fielding callback using shrunk BBL rates.

    - ``stumped`` credits the active wicketkeeper.
    - ``run out`` returns ``None`` (direct/indirect identity not guessed).
    - ``caught`` samples from the active fielding XI weighted by shrunk rate.
    """
    generator = rng or np.random.default_rng(42)

    def fielding(request):
        dismissal = getattr(request, "dismissal", None)
        if dismissal == "stumped":
            return getattr(request, "wicketkeeper", None)
        if dismissal == "run out":
            return None
        xi: Sequence[str] = getattr(request, "fielding_xi", None) or getattr(request, "fielding_team", ())
        if not xi:
            return None
        weights = np.asarray([max(1e-6, float(catch_rates.get(pid, pop_rate))) for pid in xi], dtype=float)
        total = float(weights.sum())
        if total <= 0:
            return None
        weights /= total
        return str(generator.choice(list(xi), p=weights))

    return fielding


def summarize_phase_dismissals(records: Sequence[tuple[str, str]]) -> dict[str, dict[str, int]]:
    """Aggregate ``(phase, dismissal_kind)`` pairs cleanly."""
    buckets: dict[str, Counter[str]] = {}
    for phase, kind in records:
        buckets.setdefault(phase, Counter())[kind] += 1
    return {phase: dict(counter) for phase, counter in sorted(buckets.items())}
