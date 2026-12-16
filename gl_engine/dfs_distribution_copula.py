"""Independent bounded Monte Carlo utilities for cricket fantasy research.

All distributions and relationships are caller-supplied scenario assumptions.
No upstream sports application source is used or required.
"""
import numpy as np


class EmpiricalDistributionCopula:
    """Generate reproducible Gaussian-copula samples from specified marginals."""

    def __init__(self, random_seed: int = 42):
        self.rng = np.random.default_rng(random_seed)

    def fit_distribution_family(self, role: str, mean_pts: float) -> str:
        """Declare the scenario family; this is not fitted from historical data."""
        if not np.isfinite(mean_pts) or mean_pts <= 0:
            raise ValueError("Positive finite projected points required")
        return "lognormal" if role.upper() in {"WK", "OPENER"} else "gamma"

    def sample_marginal(self, n_samples, proj_mean, proj_std, dist_family="gamma",
                        min_floor=0.0, max_guardrail=230.0):
        if type(n_samples) is not int or not 1 <= n_samples <= 1_000_000:
            raise ValueError("Sample count must be between 1 and 1000000")
        values = np.array([proj_mean, proj_std, min_floor, max_guardrail], dtype=float)
        if not np.isfinite(values).all() or proj_mean <= 0 or proj_std <= 0 or min_floor < 0 or max_guardrail <= min_floor:
            raise ValueError("Invalid marginal configuration")
        if dist_family == "lognormal":
            sigma = np.sqrt(np.log1p((proj_std / proj_mean) ** 2))
            result = self.rng.lognormal(np.log(proj_mean) - sigma * sigma / 2, sigma, n_samples)
        elif dist_family == "gamma":
            result = self.rng.gamma((proj_mean / proj_std) ** 2, proj_std ** 2 / proj_mean, n_samples)
        else:
            raise ValueError("Supported scenario families are gamma and lognormal")
        return np.clip(result, min_floor, max_guardrail)

    def _normalized_roster(self, players):
        identifiers = [p.get("id") or p.get("name") for p in players]
        if any(not isinstance(value, str) or not value for value in identifiers) or len(set(identifiers)) != len(identifiers):
            raise ValueError("Unique player identities required")
        roster = []
        for player, identifier in zip(players, identifiers):
            record = dict(player)
            record["id"] = identifier
            std = record.get("projected_std")
            if std is None:
                ceiling, floor = record.get("ceiling_score"), record.get("floor_score")
                if not isinstance(ceiling, (int, float)) or not isinstance(floor, (int, float)) or ceiling <= floor:
                    raise ValueError("Explicit projected_std or ordered floor/ceiling required")
                record["projected_std"] = (ceiling - floor) / 6
            self.fit_distribution_family(record.get("role", "BAT"), record.get("projected_points"))
            roster.append(record)
        return roster

    def build_correlation_matrix(self, players, team_a=None, team_b=None):
        """Use declared scenario relationships; missing values remain independent."""
        roster = self._normalized_roster(players)
        result = np.eye(len(roster))
        for i in range(len(roster)):
            for j in range(i + 1, len(roster)):
                forward = roster[i].get("correlations", {}).get(roster[j]["id"])
                reverse = roster[j].get("correlations", {}).get(roster[i]["id"])
                if forward is not None and reverse is not None and forward != reverse:
                    raise ValueError("Asymmetric correlation declaration")
                value = forward if forward is not None else reverse if reverse is not None else 0.0
                if not isinstance(value, (int, float)) or not np.isfinite(value) or not -.99 <= value <= .99:
                    raise ValueError("Invalid correlation")
                result[i, j] = result[j, i] = value
        try:
            np.linalg.cholesky(result)
        except np.linalg.LinAlgError as exc:
            raise ValueError("Correlation matrix must be positive definite") from exc
        return result

    def generate_correlated_samples(self, players, n_simulations=10000, team_a=None, team_b=None):
        if type(n_simulations) is not int or not 1 <= n_simulations <= 100000:
            raise ValueError("Simulation count must be between 1 and 100000")
        roster = self._normalized_roster(players)
        correlations = self.build_correlation_matrix(roster, team_a, team_b)
        normal = self.rng.standard_normal((n_simulations, len(roster))) @ np.linalg.cholesky(correlations).T
        ranks = np.argsort(np.argsort(normal, axis=0), axis=0)
        result = np.empty_like(normal)
        for index, player in enumerate(roster):
            family = self.fit_distribution_family(player.get("role", "BAT"), player["projected_points"])
            samples = self.sample_marginal(n_simulations, player["projected_points"], player["projected_std"], family)
            result[:, index] = np.sort(samples)[ranks[:, index]]
        return result
