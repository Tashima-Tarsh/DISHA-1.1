"""Bounded synthetic-field diagnostics; not a full contest or calibrated rank model."""

from typing import List, Dict, Any, Tuple
import numpy as np
from .models import Player, Lineup
from .config import DEFAULT_CONSTRAINTS

class SyntheticFieldSimulator:
    """Simulates realistic Mega Contests with genuine competing opponent fields."""

    def __init__(self, players: List[Player], field_size: int = 700000):
        self.players = players
        if type(field_size) is not int or field_size < 1:
            raise ValueError('Contest size must be a positive integer')
        if len(self.players) != len({p.id for p in self.players}):
            raise ValueError('Unique player IDs required')
        self.field_size = field_size
        self.player_map = {p.id: p for p in players}

    def _generate_synthetic_opponent_field(self, n_opponents: int = 1500) -> List[Dict[str, Any]]:
        """Generates realistic competitor rosters sampled from the public ownership distribution."""
        rng = np.random.RandomState(101)
        if len(self.players) < 11 or len({p.team for p in self.players}) != 2:
            return []
        # Selection, captain and vice-captain marginals are distinct evidence.
        if any(not p.ownership_available or p.projected_ownership is None
               or "projected_ownership" not in p.model_fields_set
               or "captain_percentage" not in p.model_fields_set
               or p.vice_captain_percentage is None for p in self.players):
            return []
        own = np.array([p.projected_ownership for p in self.players], dtype=float)
        capt = np.array([p.captain_percentage for p in self.players], dtype=float)
        vice = np.array([p.vice_captain_percentage for p in self.players], dtype=float)
        if (not np.isfinite([own, capt, vice]).all()
                or np.any(np.array([own, capt, vice]) < 0)
                or np.any(np.array([own, capt, vice]) > 100)
                or np.count_nonzero(own) < 11 or not capt.sum() or not vice.sum()):
            return []
        opponents = []
        limits = DEFAULT_CONSTRAINTS
        for _ in range(min(n_opponents, self.field_size - 1)):
            for attempt in range(20):
                selected = rng.choice(len(self.players), size=11, replace=False, p=own / own.sum())
                roster = [self.players[i] for i in selected]
                if sum(p.credits for p in roster) > 100.0 + 1e-9:
                    continue
                if any(not limits.min_players_per_team <= sum(p.team == team for p in roster) <= limits.max_players_per_team
                       for team in {p.team for p in self.players}):
                    continue
                if any(not getattr(limits, "min_" + role.lower()) <= sum(p.role == role for p in roster) <= getattr(limits, "max_" + role.lower())
                       for role in ("WK", "BAT", "AR", "BOWL")):
                    continue
                c_weights = capt[selected]
                if not c_weights.sum():
                    continue
                ci = rng.choice(len(roster), p=c_weights / c_weights.sum())
                vc_weights = vice[selected].copy()
                vc_weights[ci] = 0
                if not vc_weights.sum():
                    continue
                vi = rng.choice(len(roster), p=vc_weights / vc_weights.sum())
                opponents.append({"player_ids": [p.id for p in roster], "c_id": roster[ci].id, "vc_id": roster[vi].id})
                break
        return opponents

    def _build_correlation_matrix(self, pitch: str = "flat") -> np.ndarray:
        """Constructs cricket match correlation matrix across active players."""
        k = len(self.players)
        base = {
            ("same", "BAT", "BAT"): 0.34, ("same", "BOWL", "BOWL"): 0.22, ("same", "AR", "AR"): 0.16,
            ("same", "AR", "BOWL"): 0.14, ("same", "AR", "BAT"): 0.11, ("same", "WK", "BAT"): 0.20,
            ("same", "WK", "BOWL"): 0.18, ("opp", "BAT", "BOWL"): -0.26, ("opp", "AR", "BOWL"): -0.17,
            ("opp", "BAT", "BAT"): -0.11, ("opp", "WK", "BOWL"): -0.14
        }
        c = np.eye(k)
        for i in range(k):
            a = self.players[i]
            for j in range(i + 1, k):
                b = self.players[j]
                rel = "same" if a.team == b.team else "opp"
                r = base.get((rel, a.role, b.role), base.get((rel, b.role, a.role), 0.02))
                if rel == "same" and a.role == "BAT" and b.role == "BAT":
                    gap = abs(getattr(a, "batting_order_projected", 5) - getattr(b, "batting_order_projected", 5))
                    r *= max(0.35, 1.0 - 0.16 * gap)
                c[i, j] = c[j, i] = r
        # Repair PSD
        c = (c + c.T) / 2.0
        w, v = np.linalg.eigh(c)
        c = v @ np.diag(np.clip(w, 1e-6, None)) @ v.T
        d = np.sqrt(np.diag(c))
        return c / np.outer(d, d)

    def simulate_contest_distribution(
        self,
        candidate_lineups: List[Lineup],
        n_simulated_brackets: int = 1000,
        use_copula: bool = False
    ) -> List[Dict[str, Any]]:
        """Simulates matches where player fantasy scores are sampled from Monte Carlo distributions,
        measuring each candidate lineup's rank against a synthetic competing opponent field.
        Supports both vectorized standard Monte Carlo and Gaussian Copula correlated draws.
        """
        if type(n_simulated_brackets) is not int or n_simulated_brackets < 1:
            raise ValueError('Positive simulation count required')
        n_opponents = min(1200, self.field_size - 1)
        opponent_field = self._generate_synthetic_opponent_field(n_opponents=n_opponents)

        evaluated_portfolios = []

        # Pre-compute player distributions
        player_means = {p.id: p.projected_points for p in self.players}
        player_scales = {p.id: max(6.0, (p.ceiling_score - p.floor_score) / 4.0) for p in self.players}
        L = np.linalg.cholesky(self._build_correlation_matrix()) if use_copula else None

        # Run Monte Carlo trials
        for lineup in candidate_lineups:
            # Common random numbers make portfolio comparisons reproducible and order-independent.
            rng = np.random.RandomState(42)
            lineup_p_ids = set(p.id for p in lineup.players)
            c_id = lineup.captain.id
            vc_id = lineup.vice_captain.id

            candidate_scores = []
            ranks = []
            top_01_finishes = 0
            top_1_finishes = 0

            # 0.1% rank cutoff in the opponent field
            rank_cutoff_01 = max(1, int(np.ceil((len(opponent_field) + 1) * 0.001)))
            rank_cutoff_1 = max(1, int(np.ceil((len(opponent_field) + 1) * 0.01)))

            # Score bounded batches with one shared match outcome for candidate and opponents.
            # This avoids millions of Python dictionary lookups without changing roster weights.
            player_ids = [p.id for p in self.players]
            player_index = {pid: index for index, pid in enumerate(player_ids)}
            means = np.array([player_means[pid] for pid in player_ids])
            scales = np.array([player_scales[pid] for pid in player_ids])
            candidate_weights = np.zeros(len(player_ids))
            for player in lineup.players:
                candidate_weights[player_index[player.id]] = 2.0 if player.id == c_id else 1.5 if player.id == vc_id else 1.0
            opponent_weights = np.zeros((len(opponent_field), len(player_ids)))
            for row, opponent in enumerate(opponent_field):
                for pid in opponent["player_ids"]:
                    opponent_weights[row, player_index[pid]] = 2.0 if pid == opponent["c_id"] else 1.5 if pid == opponent["vc_id"] else 1.0
            for start in range(0, n_simulated_brackets, 250):
                count = min(250, n_simulated_brackets - start)
                if use_copula and L is not None:
                    std_normals = rng.standard_normal((count, len(player_ids)))
                    correlated_normals = std_normals @ L.T
                    points = np.maximum(0.0, means + scales * correlated_normals)
                else:
                    points = np.maximum(0.0, rng.normal(means, scales, size=(count, len(player_ids))))
                scores = points @ candidate_weights
                opponent_scores = points @ opponent_weights.T
                # Equal lineups tie; floating-point reduction order must not create a higher rank.
                batch_ranks = 1 + np.count_nonzero(opponent_scores > scores[:, None] + 1e-9, axis=1)
                candidate_scores.extend(scores.tolist())
                ranks.extend(batch_ranks.tolist())
                top_01_finishes += int(np.count_nonzero(batch_ranks <= rank_cutoff_01))
                top_1_finishes += int(np.count_nonzero(batch_ranks <= rank_cutoff_1))

            scores_arr = np.array(candidate_scores)
            ranks_arr = np.array(ranks)

            p_top_01 = float(top_01_finishes / n_simulated_brackets)
            p_top_1 = float(top_1_finishes / n_simulated_brackets)
            median_rank = float(np.median(ranks_arr))

            observed_duplicates = sum(
                set(opponent["player_ids"]) == lineup_p_ids and opponent["c_id"] == c_id and opponent["vc_id"] == vc_id
                for opponent in opponent_field
            )
            has_field = bool(opponent_field)
            sampled_spots = len(opponent_field) + 1 if has_field else 0

            evaluated_portfolios.append({
                "team_name": lineup.team_name,
                "scenario": lineup.scenario_tag,
                "captain": lineup.captain.name,
                "vice_captain": lineup.vice_captain.name,
                "contest_spots": self.field_size,
                "simulated_spots_evaluated": sampled_spots,
                "competing_opponents_simulated": len(opponent_field),
                "expected_points": round(float(np.mean(scores_arr)), 1),
                "ceiling_p90": round(float(np.percentile(scores_arr, 90)), 1),
                "ceiling_p99": round(float(np.percentile(scores_arr, 99)), 1),
                "ceiling_p99_9": round(float(np.percentile(scores_arr, 99.9)), 1),
                "projected_field_duplicates": None,
                "sample_duplicate_count": observed_duplicates if has_field else None,
                "empirical_median_finish_rank": f"#{int(median_rank)} of {sampled_spots}" if has_field else None,
                "win_rate_percentile_rank": f"Top {(median_rank / sampled_spots * 100):.1f}% Sample Median" if has_field else None,
                "p_top_0_1_pct": round(p_top_01 * 100, 2) if has_field else None,
                "p_top_1_pct": round(p_top_1 * 100, 2) if has_field else None,
                "simulation_gpp_verdict": "SYNTHETIC_SAMPLE_ONLY" if has_field else "FIELD_UNAVAILABLE",
                "status": "SYNTHETIC_FIELD_SAMPLE_UNCALIBRATED" if has_field else "FIELD_UNAVAILABLE_MISSING_EVIDENCE_OR_LEGAL_OPPONENTS",
                "simulation_engine": "GAUSSIAN_COPULA_CORRELATED_MONTE_CARLO" if use_copula else "INDEPENDENT_NORMAL_MONTE_CARLO",
                "calibration_status": "MODEL_ESTIMATE_UNCALIBRATED"
            })

        return evaluated_portfolios
