import numpy as np
import pytest

from gl_engine.dfs_contest_simulator import DFSContestSimulator, Dream11ContestStructure
from gl_engine.dfs_distribution_copula import EmpiricalDistributionCopula


def players():
    return [{"id": f"p{i}", "name": f"Player {i}", "team": "A" if i < 11 else "B",
             "role": "WK" if i % 11 == 0 else "BAT" if i % 11 < 5 else "AR" if i % 11 < 7 else "BOWL",
             "credits": 8.5, "projected_points": 30 + i, "projected_std": 5,
             "projected_ownership": 20 + i} for i in range(22)]


def test_copula_preserves_marginals_shape_and_reproducibility():
    roster = players()
    roster[0]["correlations"] = {"p1": .5}
    first = EmpiricalDistributionCopula(42).generate_correlated_samples(roster, 200)
    second = EmpiricalDistributionCopula(42).generate_correlated_samples(roster, 200)
    np.testing.assert_array_equal(first, second)
    assert first.shape == (200, 22)
    assert np.isfinite(first).all()
    assert np.corrcoef(first[:, 0], first[:, 1])[0, 1] > .3


def test_independent_correlation_default_and_invalid_inputs():
    roster = players()
    matrix = EmpiricalDistributionCopula().build_correlation_matrix(roster)
    np.testing.assert_array_equal(matrix, np.eye(22))
    with pytest.raises(ValueError, match="positive definite"):
        roster = players()
        roster[0]["correlations"] = {"p1": .99, "p2": -.99}
        roster[1]["correlations"] = {"p0": .99, "p2": .99}
        roster[2]["correlations"] = {"p0": -.99, "p1": .99}
        EmpiricalDistributionCopula().build_correlation_matrix(roster[:3])
    roster = players()
    with pytest.raises(ValueError, match="projected_std"):
        roster[0].pop("projected_std")
        EmpiricalDistributionCopula().generate_correlated_samples(roster, 2)
    with pytest.raises(ValueError, match="families"):
        EmpiricalDistributionCopula().sample_marginal(10, 20, 5, "unknown")
    reciprocal = players()[:2]
    reciprocal[1]["correlations"] = {reciprocal[0]["id"]: .25}
    matrix = EmpiricalDistributionCopula().build_correlation_matrix(reciprocal)
    assert matrix[0, 1] == matrix[1, 0] == .25
    name_only = [{key: value for key, value in player.items() if key != "id"} for player in players()]
    assert EmpiricalDistributionCopula().generate_correlated_samples(name_only, 4).shape == (4, 22)


def contest():
    return {"name": "Synthetic research only", "entry_fee": 10, "total_spots": 100,
            "payout_tiers": [{"min_rank": 1, "max_rank": 1, "prize_per_spot": 100},
                             {"min_rank": 2, "max_rank": 10, "prize_per_spot": 5}]}


def lineup():
    return {"name": "Research XI", "captain": "p0", "vice_captain": "p1",
            "players": [{"id": f"p{i}"} for i in (0, 1, 2, 3, 5, 6, 7, 11, 12, 13, 14)]}


def test_contest_scenario_deterministic_and_explicitly_uncertified():
    roster = players()
    matrix = np.arange(2200, dtype=float).reshape(100, 22)
    first = DFSContestSimulator(contest(), random_seed=7).simulate_tournament([lineup()], matrix, roster, 20)
    second = DFSContestSimulator(contest(), random_seed=7).simulate_tournament([lineup()], matrix, roster, 20)
    assert first == second
    assert first[0]["status"] == "SIMULATED_SCENARIO_NOT_OBSERVED_OR_CERTIFIED"
    assert DFSContestSimulator(contest()).allocate_prize_for_rank(2) == 5
    assert DFSContestSimulator(contest()).allocate_prize_for_rank(11) == 0
    assert DFSContestSimulator(contest()).allocate_prize_for_rank(1, 2) == 52.5


def test_contest_rejects_invalid_lineups_and_missing_ownership():
    illegal = players()
    for player in illegal:
        player["role"] = "UNKNOWN"
    with pytest.raises(ValueError, match="role|valid opponent"):
        DFSContestSimulator(contest()).generate_lineup_level_field(illegal, 1)

    with pytest.raises(ValueError, match="ownership"):
        bad = players()
        bad[0].pop("projected_ownership")
        DFSContestSimulator(contest()).generate_lineup_level_field(bad, 1)
    with pytest.raises(ValueError, match="role|team composition|credit"):
        bad = players()
        for player in bad[:11]:
            player["role"] = "BAT"
        DFSContestSimulator(contest()).simulate_tournament([lineup()], np.ones((2, 22)), bad, 2)

    with pytest.raises(ValueError, match="ownership"):
        bad = players()
        bad[0].pop("projected_ownership")
        DFSContestSimulator(contest()).generate_lineup_level_field(bad, 1)
    with pytest.raises(ValueError, match="differ"):
        bad = lineup()
        bad["vice_captain"] = "p0"
        DFSContestSimulator(contest()).simulate_tournament([bad], np.ones((2, 22)), players(), 2)
    with pytest.raises(ValueError, match="Unknown"):
        bad = lineup()
        bad["players"][0] = {"id": "unknown"}
        bad["captain"] = "unknown"
        DFSContestSimulator(contest()).simulate_tournament([bad], np.ones((2, 22)), players(), 2)
    with pytest.raises(ValueError, match="contiguous"):
        bad = contest()
        bad["payout_tiers"][1]["min_rank"] = 3
        DFSContestSimulator(bad)
