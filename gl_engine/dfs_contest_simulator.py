"""Independent scenario evaluation for explicitly supplied fantasy contests.

Outputs describe simulated scenarios, not observed contest results, official
Dream11 settlement, or a recommendation to enter a paid contest.
"""
import numpy as np


class Dream11ContestStructure:
    """Illustrative user-supplied contest templates; not official or live data."""
    MEGA_CONTEST_700K = {"name": "UNVERIFIED_ILLUSTRATIVE_CONTEST", "entry_fee": 49.0,
                         "total_spots": 700000, "payout_tiers": [
                             {"min_rank": 1, "max_rank": 1, "prize_per_spot": 15000000.0},
                             {"min_rank": 2, "max_rank": 2, "prize_per_spot": 1000000.0}]}
    MINI_GL_50K = {"name": "UNVERIFIED_ILLUSTRATIVE_MINI_CONTEST", "entry_fee": 29.0,
                   "total_spots": 50000, "payout_tiers": [{"min_rank": 1, "max_rank": 1, "prize_per_spot": 1000000.0}]}
    HEAD_TO_HEAD_WINNER_TAKE_ALL = {"name": "UNVERIFIED_ILLUSTRATIVE_WINNER_TAKE_ALL",
                                    "entry_fee": 99.0, "total_spots": 600,
                                    "payout_tiers": [{"min_rank": 1, "max_rank": 1, "prize_per_spot": 50000.0}]}


def _contest(value):
    if not isinstance(value, dict) or not isinstance(value.get("name"), str) or not value["name"]:
        raise ValueError("Explicit contest identity required")
    if not isinstance(value.get("entry_fee"), (int, float)) or not 0 <= value["entry_fee"] <= 100000:
        raise ValueError("Invalid entry fee")
    if type(value.get("total_spots")) is not int or not 2 <= value["total_spots"] <= 10000000:
        raise ValueError("Invalid contest size")
    tiers = value.get("payout_tiers")
    if not isinstance(tiers, list) or not tiers:
        raise ValueError("Explicit dated payout tiers required")
    previous = 0
    for tier in tiers:
        low, high, prize = tier.get("min_rank"), tier.get("max_rank"), tier.get("prize_per_spot")
        if any(type(item) is not int for item in (low, high)) or low != previous + 1 or high < low:
            raise ValueError("Payout ranks must be contiguous")
        if not isinstance(prize, (int, float)) or not np.isfinite(prize) or prize < 0:
            raise ValueError("Invalid payout")
        previous = high
    return value


class DFSContestSimulator:
    def __init__(self, contest_structure=None, pct_field_using_stacks=None, random_seed=101):
        if pct_field_using_stacks is not None:
            raise ValueError("Stack modeling requires an explicit calibrated scenario model")
        self.contest = _contest(contest_structure or Dream11ContestStructure.MEGA_CONTEST_700K)
        self.rng = np.random.default_rng(random_seed)
        self.constraints = self.contest.get("roster_constraints", {"max_per_team": 7, "max_credits": 100,
                                                                  "roles": {"WK": (1, 4), "BAT": (1, 6), "AR": (1, 4), "BOWL": (1, 6)}})

    @staticmethod
    def _validate_roster(indices, players, constraints):
        if len(indices) != 11 or len(set(indices)) != 11:
            raise ValueError("Eleven unique players required")
        selected = [players[index] for index in indices]
        teams = {player.get("team") for player in selected}
        if len(teams) > 2 or any(sum(player.get("team") == team for player in selected) > constraints["max_per_team"] for team in teams):
            raise ValueError("Invalid contest team composition")
        roles = {role: 0 for role in constraints["roles"]}
        for player in selected:
            if player.get("role") not in constraints["roles"]:
                raise ValueError("Unknown or missing contest role")
            roles[player["role"]] += 1
        if any(not low <= roles[role] <= high for role, (low, high) in constraints["roles"].items()):
            raise ValueError("Invalid contest role composition")
        if not all(isinstance(player.get("credits"), (int, float)) and player["credits"] > 0 for player in selected):
            raise ValueError("Explicit player credits required")
        if sum(player["credits"] for player in selected) > constraints["max_credits"]:
            raise ValueError("Contest credit limit exceeded")

    def generate_lineup_level_field(self, players, n_opponents=2000):
        """Sample validated field scenarios from explicit ownership estimates."""
        if type(n_opponents) is not int or not 1 <= n_opponents <= 100000:
            raise ValueError("Invalid opponent count")
        count = len(players)
        if count < 11:
            raise ValueError("At least eleven players required")
        ids = [p.get("id") or p.get("name") for p in players]
        if any(not isinstance(value, str) or not value for value in ids) or len(set(ids)) != count:
            raise ValueError("Unique player IDs required")
        weights = np.array([p.get("projected_ownership") for p in players], dtype=float)
        if not np.isfinite(weights).all() or (weights < 0).any() or weights.sum() <= 0:
            raise ValueError("Explicit nonnegative opponent ownership estimates required")
        weights /= weights.sum()
        result = []
        for _ in range(n_opponents):
            for attempt in range(100):
                selected = self.rng.choice(count, size=11, replace=False, p=weights)
                try:
                    self._validate_roster(selected.tolist(), players, self.constraints)
                    break
                except ValueError:
                    if attempt == 99:
                        raise ValueError("Cannot generate valid opponent lineups from supplied pool")
            captain, vice = self.rng.choice(selected, size=2, replace=False)
            result.append({"indices": selected.tolist(), "c_idx": int(captain), "vc_idx": int(vice)})
        return result

    def allocate_prize_for_rank(self, finish_rank, ties_count=1):
        if type(finish_rank) is not int or finish_rank < 1 or type(ties_count) is not int or ties_count < 1:
            raise ValueError("Rank and tie count must be positive integers")
        if finish_rank + ties_count - 1 > self.contest["total_spots"]:
            raise ValueError("Tied ranks exceed contest size")
        total = 0.0
        for rank in range(finish_rank, finish_rank + ties_count):
            total += next((tier["prize_per_spot"] for tier in self.contest["payout_tiers"]
                           if tier["min_rank"] <= rank <= tier["max_rank"]), 0.0)
        return total / ties_count

    def simulate_tournament(self, candidate_lineups, simulated_matrix, players, n_opponents=1500):
        matrix = np.asarray(simulated_matrix, dtype=float)
        if matrix.ndim != 2 or not matrix.shape[0] or matrix.shape[1] != len(players) or not np.isfinite(matrix).all():
            raise ValueError("Finite simulation matrix must match players")
        opponents = self.generate_lineup_level_field(players, n_opponents)
        weights = np.zeros((len(opponents), len(players)))
        for row, opponent in enumerate(opponents):
            for index in opponent["indices"]:
                weights[row, index] = 2.0 if index == opponent["c_idx"] else 1.5 if index == opponent["vc_idx"] else 1.0
        opponent_scores = matrix @ weights.T
        lookup = {p["id"]: i for i, p in enumerate(players)}
        names = {p["name"]: i for i, p in enumerate(players) if isinstance(p.get("name"), str)}
        results = []
        for lineup in candidate_lineups:
            captain, vice = lineup.get("captain"), lineup.get("vice_captain")
            captain = captain.get("id") or captain.get("name") if isinstance(captain, dict) else getattr(captain, "id", captain)
            vice = vice.get("id") or vice.get("name") if isinstance(vice, dict) else getattr(vice, "id", vice)
            if captain == vice:
                raise ValueError("Captain and vice-captain must differ")
            selected = [(p.get("id") or p.get("name")) if isinstance(p, dict) else getattr(p, "id", p) for p in lineup.get("players", [])]
            if len(selected) != 11 or len(set(selected)) != 11 or not {captain, vice} <= set(selected):
                raise ValueError("Eleven unique players and selected leaders required")
            if any(value not in lookup and value not in names for value in selected):
                raise ValueError("Unknown lineup player")
            self._validate_roster([lookup.get(value, names.get(value)) for value in selected], players, self.constraints)
            vector = np.zeros(len(players))
            for value in selected:
                index = lookup.get(value, names.get(value))
                vector[index] = 2.0 if value == captain else 1.5 if value == vice else 1.0
            scores = matrix @ vector
            ahead = (opponent_scores > scores[:, None]).sum(axis=1)
            tied = (opponent_scores == scores[:, None]).sum(axis=1)
            ranks = 1 + ahead * self.contest["total_spots"] / len(opponents)
            prize = np.array([self.allocate_prize_for_rank(min(self.contest["total_spots"], max(1, int(rank))), 1 + int(ties))
                              if rank <= self.contest["total_spots"] else 0.0
                              for rank, ties in zip(ranks, tied)])
            exact_duplicates = sum(set(opponent["indices"]) == {lookup.get(value, names.get(value)) for value in selected}
                                   and opponent["c_idx"] == lookup.get(captain, names.get(captain))
                                   and opponent["vc_idx"] == lookup.get(vice, names.get(vice))
                                   for opponent in opponents)
            roi = (prize.mean() - self.contest["entry_fee"]) / self.contest["entry_fee"] * 100 if self.contest["entry_fee"] else None
            results.append({"team_name": lineup.get("name", lineup.get("team_name", "Lineup")),
                            "scenario_tag": lineup.get("scenario_tag", "RESEARCH_SCENARIO"),
                            "captain": captain, "vice_captain": vice, "contest_name": self.contest["name"],
                            "entry_fee": self.contest["entry_fee"],
                            "simulated_spots": self.contest["total_spots"],
                            "expected_fantasy_pts": float(scores.mean()),
                            "ceiling_p99": float(np.percentile(scores, 99)),
                            "p_rank_1_pct": float(np.mean(ranks <= 1) * 100),
                            "p_top_10_pct": float(np.mean(ranks <= 10) * 100),
                            "p_top_0_1_pct": float(np.mean(ranks <= self.contest["total_spots"] * .001) * 100),
                            "p_top_1_pct": float(np.mean(ranks <= self.contest["total_spots"] * .01) * 100),
                            "p_itm_cash_pct": None,
                            "expected_prize_num": float(prize.mean()),
                            "expected_prize_ev": float(prize.mean()),
                            "projected_field_duplicates": int(round(exact_duplicates * self.contest["total_spots"] / len(opponents))),
                            "scenario_net_roi_pct": roi,
                            "net_roi_pct": roi,
                            "tournament_verdict": "UNVERIFIED_SCENARIO_NOT_A_TEAM_RECOMMENDATION",
                            "status": "SIMULATED_SCENARIO_NOT_OBSERVED_OR_CERTIFIED"})
        return results
