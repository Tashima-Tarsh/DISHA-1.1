import numpy as np

from gl_engine.intelligence.bbl_st_as_evidence import (
    aligned_captaincy, model_coverage, reconcile_research_lineup, require_fixture_execution,
)


def test_st_as_gate_blocks_unconfirmed_xi_toss_and_hero11():
    fixture = {"provider_id": "1545500", "competition": "Big Bash League", "playing_xi": None, "toss": None}
    identities = [{"name": "Lachlan Bangs", "status": "UNRESOLVED_CANONICAL_IDENTITY", "cricsheet_id": None}]
    report = require_fixture_execution(fixture, identities, [])
    assert report["simulations_executed"] == 0
    assert "CONFIRMED_22_PLAYER_XI" in report["missing"]
    assert "CONFIRMED_TOSS_AND_DECISION" in report["missing"]
    assert "VERIFIED_HERO11_CREDITS" in report["missing"]
    assert "ALL_22_CANONICAL_IDENTITIES" in report["missing"]
    assert report["contest_rank_predictions_enabled"] is False


def test_population_fallback_does_not_invent_coefficients():
    rows = [{"name": "Sam Konstas", "cricsheet_id": "3c34c9e1", "status": "RESOLVED"},
            {"name": "Lachlan Bangs", "cricsheet_id": None, "status": "UNRESOLVED_CANONICAL_IDENTITY"}]
    coverage = model_coverage({"features": ["batter=existing"]}, {"players": {}}, rows)
    assert all(row["mode"] == "DECLARED_POPULATION_COLD_START" for row in coverage)
    assert all(row["invented_coefficients"] is False for row in coverage)


def test_joint_captaincy_arithmetic_exactly_two_and_one_point_five():
    ids = [f"p{i}" for i in range(22)]
    values = np.random.default_rng(42).normal(size=(100, 22))
    selected = ids[:11]
    result = aligned_captaincy(values, ids, selected, "p0", "p1")
    expected = sum(values[:, i] * (2 if i == 0 else 1.5 if i == 1 else 1) for i in range(11))
    assert np.allclose(result["team_scores"], expected, rtol=0, atol=1e-10)
    assert result["joint_correlation"].shape == (22, 22)


def test_research_lineup_objective_and_cvc_mean_are_distinct():
    players = []
    prediction = {}
    for i in range(11):
        pid = f"p{i}"
        players.append({"id": pid, "side": "A" if i < 7 else "B", "role": "BAT" if i < 5 else "BOWL" if i < 8 else "AR" if i < 10 else "WK",
                        "credits": 8, "ownership": 0, "captain": i == 0, "vice_captain": i == 1})
        prediction[pid] = {"mean": 10, "quantiles": [4, 10, 20]}
    team = {"mode": "GL", "players": players, "ownership_weight": .1,
            "rules": {"credit_budget": 100, "max_per_side": 7, "captain_multiplier": 2, "vice_multiplier": 1.5,
                       "role_limits": {"BAT": [1, 8], "BOWL": [1, 8], "AR": [1, 8], "WK": [1, 8]}},
            "modeled_partial_score_mean": 125, "objective": 187.5, "rank_probability": None}
    result = reconcile_research_lineup(team, prediction)
    assert result["cvc_weighted_raw_mean"] == 125
    assert result["documented_optimizer_objective"] == 187.5
    assert result["rank_probability"] is None
