"""Hierarchical empirical-Bayes player estimates with explicit uncertainty."""
from dataclasses import dataclass


@dataclass(frozen=True)
class PlayerPrior:
    mean: float
    effective_sample: float


def shrink_rate(observed, total, prior_mean, prior_strength):
    if observed < 0 or total < 0 or prior_strength <= 0:
        raise ValueError("Invalid evidence")
    return (observed + prior_mean * prior_strength) / (total + prior_strength) if total + prior_strength else prior_mean


def player_prior(stats, global_mean, prior_strength=80):
    if prior_strength <= 0 or global_mean < 0:
        raise ValueError("Invalid prior")
    return PlayerPrior(global_mean, float(prior_strength))


def batting_estimate(stats, global_mean, prior_strength=80):
    if not stats["deliveries"]:
        return {"runs_per_delivery": global_mean, "effective_sample": 0.0, "status": "NO_OBSERVED_BATTING_EVIDENCE"}
    rate = shrink_rate(stats["runs"], stats["deliveries"], global_mean, prior_strength)
    return {"runs_per_delivery": rate, "effective_sample": float(stats["deliveries"]), "status": "OBSERVED_SHRUNK"}


def bowling_estimate(stats, global_mean, prior_strength=80):
    if not stats["bowling_deliveries"]:
        return {"runs_per_delivery": global_mean, "effective_sample": 0.0, "status": "NO_OBSERVED_BOWLING_EVIDENCE"}
    rate = shrink_rate(stats["conceded"], stats["bowling_deliveries"], global_mean, prior_strength)
    return {"runs_per_delivery": rate, "effective_sample": float(stats["bowling_deliveries"]), "status": "OBSERVED_SHRUNK"}


def matchup_estimate(stats, global_mean, prior_strength=40):
    if not stats["deliveries"]:
        return {"runs_per_delivery": global_mean, "effective_sample": 0.0, "status": "NO_OBSERVED_MATCHUP_EVIDENCE"}
    return {"runs_per_delivery": shrink_rate(stats["runs"], stats["deliveries"], global_mean, prior_strength),
            "effective_sample": float(stats["deliveries"]), "status": "OBSERVED_SHRUNK"}


def global_batting_prior(players):
    deliveries = sum(stats["deliveries"] for stats in players.values())
    runs = sum(stats["runs"] for stats in players.values())
    return runs / deliveries if deliveries else 1.0


def global_bowling_prior(players):
    deliveries = sum(stats["bowling_deliveries"] for stats in players.values())
    runs = sum(stats["conceded"] for stats in players.values())
    return runs / deliveries if deliveries else 1.0
