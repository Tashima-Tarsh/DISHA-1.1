"""Conditional delivery probabilities from observed player and matchup evidence."""
from collections import Counter
import numpy as np

from .delivery import OUTCOMES


def conditional_probabilities(player, global_probabilities, *, strength=80):
    """Return a normalized nine-event distribution with empirical-Bayes shrinkage."""
    if not player or not player["batting"]["deliveries"]:
        return np.asarray(global_probabilities, dtype=float) / sum(global_probabilities)
    stats = player["batting"]
    n = stats["deliveries"]
    runs = stats["runs"]
    dismissals = stats["dismissals"]
    fours, sixes = stats["fours"], stats["sixes"]
    dots = stats["dots"]
    singles = max(0, n - dismissals - fours - sixes - dots)
    observed = np.array([dots, singles, 0, 0, fours, sixes, dismissals, 0, 0], dtype=float)
    # The observed aggregate lacks twos/threes and extras; retain the global
    # distribution for those classes rather than inventing player-specific rates.
    prior = np.asarray(global_probabilities, dtype=float)
    probabilities = (observed + strength * prior / prior.sum()) / (n + strength)
    if not np.isfinite(probabilities).all() or probabilities.sum() <= 0:
        raise ValueError("Invalid conditional probabilities")
    return probabilities / probabilities.sum()


def match_probabilities(batter, bowler, global_probabilities, *, strength=80):
    stats = batter.get("matchups", {}).get(bowler, {}) if batter else {}
    if not stats:
        return conditional_probabilities(batter, global_probabilities, strength=strength)
    observed = np.array([stats["runs"] == 0, stats["runs"] == 1, stats["runs"] == 2, stats["runs"] == 3,
                         stats["runs"] == 4, stats["runs"] == 6, stats["dismissals"] > 0, 0, 0], dtype=float)
    base = conditional_probabilities(batter, global_probabilities, strength=strength)
    prior = np.asarray(base, dtype=float)
    probabilities = (observed + strength * prior) / (stats["deliveries"] + strength)
    return probabilities / probabilities.sum()
