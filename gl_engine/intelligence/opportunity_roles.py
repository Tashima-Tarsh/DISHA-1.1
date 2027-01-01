"""General role-safe bowling-attack inclusion helper.

Prevents confirmed ``BOWL``-role debutants or zero-history bowlers from being
silently dropped from ``bowler_ids`` (which previously pushed all missing overs
onto part-time all-rounders). Never hardcodes player names or venues.
"""
from __future__ import annotations

from statistics import median
from typing import Mapping, Sequence


def include_unseen_role_bowlers(
    ids: Sequence[str],
    roles: Mapping[str, str | None],
    weights: Sequence[float],
) -> tuple[list[str], list[float], list[str]]:
    """Keep all positive-weight bowlers and include zero-history ``BOWL`` players.

    Zero-history ``BOWL`` players receive the median of observed positive
    ``BOWL`` weights (or the median of all positive weights if no ``BOWL`` has
    observed history). If no positive weight exists at all, nothing is fabricated
    and the caller's insufficient-workload check fails closed.
    """
    if len(ids) != len(weights):
        raise ValueError("ids and weights must have equal length")

    selected: list[str] = []
    chosen_weights: list[float] = []
    observed_bowl: list[float] = []
    observed_any: list[float] = []

    for pid, raw_w in zip(ids, weights):
        w = float(raw_w)
        if w > 0.0:
            observed_any.append(w)
            if roles.get(pid) == "BOWL":
                observed_bowl.append(w)

    prior_weight = (
        float(median(observed_bowl))
        if observed_bowl
        else (float(median(observed_any)) if observed_any else 0.0)
    )

    added: list[str] = []
    for pid, raw_w in zip(ids, weights):
        w = float(raw_w)
        if w > 0.0:
            selected.append(pid)
            chosen_weights.append(w)
        elif roles.get(pid) == "BOWL" and prior_weight > 0.0:
            selected.append(pid)
            chosen_weights.append(prior_weight)
            added.append(pid)

    return selected, chosen_weights, added
