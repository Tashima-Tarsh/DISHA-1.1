"""Hidden-gem evidence gating and C/VC arithmetic regression tests."""
import numpy as np
import pytest

from gl_engine.intelligence.hidden_gems import (
    GL_COMBINATION_STRATEGIES,
    analyze,
    classify_player,
    cvc_metrics,
    optimize_hidden_cvc,
)


def fixture_samples():
    ids = [f"p{i}" for i in range(22)]
    # p0 has high ceiling with low ownership; p1 and p3 fail to make the top XI.
    x = np.full((48, 22), 20.0)
    x[:, 0] = np.arange(48) % 3 + 40
    x[:, 1] = -5
    x[:, 2] = 25
    x[:, 3] = 10
    for index in range(4, 22):
        x[:, index] = 20 + index / 10
    return ids, x


def rows(ids):
    roles = ("WK", "BAT", "AR", "BOWL")
    return [{"id": pid, "name": pid, "side": "A" if i < 11 else "B", "role": roles[i % 4],
             "eligible": True, "source": "controlled-scenario",
             "ownership": 10.0 if i == 0 else 80.0 if i == 1 else 5.0 if i == 3 else None,
             "captain_ownership": None if i == 0 else 5.0,
             "vice_ownership": None if i == 0 else 3.0} for i, pid in enumerate(ids)]


def test_hidden_gem_is_not_low_ownership_alone():
    ids, x = fixture_samples()
    report = analyze(ids, x, rows(ids))
    assert [row["id"] for row in report["top_hidden_gems"]] == ["p0"]
    assert report["top_overselected_traps"][0]["id"] == "p1"
    assert report["top_hidden_captains"] == []
    assert report["top_differential_players"][0]["score_leverage_percentage_points"] > 0
    assert report["unexpected_role_changes"] == []
    assert report["most_probable_match_winning_scenario"] is None
    assert report["rank_probability_calibrated"] is False
    assert report["candidate_strategies"] == list(GL_COMBINATION_STRATEGIES)


def test_hidden_cvc_positive_leverage_with_observed_ownership():
    ids, x = fixture_samples()
    evidence = rows(ids)
    evidence[0]["captain_ownership"] = 1.0
    evidence[0]["vice_ownership"] = 1.0
    report = analyze(ids, x, evidence)
    assert report["top_hidden_captains"][0]["id"] == "p0"
    assert report["top_hidden_captains"][0]["captain_leverage_percentage_points"] == 99
    assert report["top_hidden_vice_captains"][0]["id"] == "p0"
    archetypes = {g["type"] for g in report["top_hidden_gems"][0]["gem_types"]}
    assert "hidden_captain" in archetypes
    assert "hidden_vice_captain" in archetypes


def test_cvc_metrics_and_unknown_ownership():
    ids, x = fixture_samples()
    selected = ids[:11]
    result = cvc_metrics(ids, x, rows(ids), lineup=selected, captain="p0", vice_captain="p2")
    assert result["top_scorer_frequency_ties_split"] == 1
    assert result["top_three_frequency_including_ties"] == 1
    assert result["captain_ownership"] is None
    assert result["captain_ownership_advantage"] is None
    assert result["vice_ownership_advantage"] == 97
    assert result["team_below_own_median_frequency"] == pytest.approx(1 / 3)


def test_hidden_cvc_requires_observed_cvc_ownership():
    ids, x = fixture_samples()
    report = analyze(ids, x, rows(ids))
    assert "p0" not in {row["id"] for row in report["top_hidden_captains"]}
    assert "p0" not in {row["id"] for row in report["top_hidden_vice_captains"]}


def test_tied_top_scores_split_share_instead_of_using_player_order():
    ids, x = fixture_samples()
    report = analyze(ids, np.zeros((24, 22)), rows(ids))
    assert all(row["top_score_share_ties_split"] == pytest.approx(1 / 22)
               for row in report["top_differential_players"])


def test_duplicate_count_uses_player_indices_and_generated_field_status():
    ids, x = fixture_samples()
    class Field:
        rosters = np.zeros((200, 11), dtype=int)
        ownership_assumptions = {"status": "COMPLETE_MARGINALS_SUPPLIED"}

        def duplicate_count(self, xi, c, v):
            assert xi == list(range(11))
            assert (c, v) == (0, 2)
            return 20

    result = cvc_metrics(ids, x, rows(ids), lineup=ids[:11], captain="p0",
                         vice_captain="p2", field=Field())
    assert result["exact_duplicate_entries"] == 20
    assert result["duplicate_entry_frequency"] == 0.1
    assert result["duplicate_field_status"] == "COMPLETE_MARGINALS_SUPPLIED"


def test_phase18_classification_archetypes_scenarios_and_cvc_optimizer():
    assert classify_player(94, -23) == "Potential trap"
    assert classify_player(82, 7) == "Strong core"
    assert classify_player(32, 29) == "Differential"
    assert classify_player(12, 36) == "Hidden gem"
    assert classify_player(4, 27) == "Hidden trump"
    assert classify_player(2, -1) == "Weak differential"
    assert classify_player(None, 10) == "Unclassified"

    ids, x = fixture_samples()
    evidence = rows(ids)
    evidence[0]["captain_ownership"] = 1.0
    evidence[0]["vice_ownership"] = 1.0
    evidence[0]["batting_promotion_prob"] = 0.65
    evidence[0]["role_change"] = "Promoted to open"
    labels = ["pacer_dominance"] * 30 + ["spin_choke"] * 18
    report = analyze(ids, x, evidence, scenario_labels=labels)
    assert report["most_probable_match_winning_scenario"]["scenario"] == "pacer_dominance"
    assert report["alternative_upset_scenarios"][0]["scenario"] == "spin_choke"
    assert report["unexpected_role_changes"][0]["id"] == "p0"
    assert any(g["type"] == "unexpected_opener" for g in report["top_hidden_gems"][0]["gem_types"])

    ranked_cvc = optimize_hidden_cvc(ids, x, evidence, lineup=ids[:11], limit=2)
    assert len(ranked_cvc) == 2
    assert ranked_cvc[0]["captain_id"] == "p0"


def test_invalid_inputs_fail_closed():
    ids, x = fixture_samples()
    with pytest.raises(ValueError, match="scenario"):
        analyze(ids, x[:1], rows(ids))
    with pytest.raises(ValueError, match="ownership"):
        bad = rows(ids)
        bad[0]["ownership"] = 200
        analyze(ids, x, bad)
    with pytest.raises(ValueError, match="Distinct captain"):
        cvc_metrics(ids, x, rows(ids), lineup=ids[:11], captain="p0", vice_captain="p0")



def test_gl_portfolio_duplication_math_and_diversity():
    from gl_engine.intelligence.hidden_gems import (
        duplication_adjusted_gl_score,
        estimate_duplication,
        optimize_gl_portfolio,
    )

    # Negative gain must be penalized more (more negative) when duplicates increase.
    assert duplication_adjusted_gl_score(-20.0, 10.0) < duplication_adjusted_gl_score(-20.0, 0.0)
    assert duplication_adjusted_gl_score(20.0, 10.0) < duplication_adjusted_gl_score(20.0, 0.0)

    ids, x = fixture_samples()
    evidence = rows(ids)
    for i, row in enumerate(evidence):
        row["credits"] = 8.0
        row["ownership"] = 90.0
        row["captain_ownership"] = 40.0
        row["vice_ownership"] = 30.0
    # Probability must clamp <= 1.0 so est_duplicates never exceeds contest_size.
    dups = estimate_duplication(evidence, list(range(11)), 0, 1, contest_size=1000, clustering_factor=10000.0)
    assert 0 <= dups <= 1000.0

    # Zero-score scenario matrix must not crash weights normalization.
    rules = {"credit_budget": 100.0, "max_per_side": 7, "role_limits": {"WK": (1, 4), "BAT": (2, 6), "AR": (1, 4), "BOWL": (2, 6)}}
    zero_port = optimize_gl_portfolio(ids, np.zeros((24, 22)), evidence, rules=rules, total_teams=2, n_candidates=200)
    assert zero_port["validated"] is False
    assert zero_port["rank_probability_calibrated"] is False
    assert len(zero_port["teams"]) <= 2



def test_rank1_importance_sampling_and_contract_v1_1_calibration():
    from gl_engine.intelligence.hidden_gems import (
        calibrate_contest_v1_1,
        estimate_rank1_importance_sampling,
    )

    rng = np.random.default_rng(7)
    base_scores = rng.normal(loc=650.0, scale=60.0, size=500)
    # 5-sigma tail event (~1e-6 to 1e-7)
    tail = estimate_rank1_importance_sampling(base_scores, 950.0, n_importance_samples=5000, seed=7)
    assert 0.0 < tail["estimated_probability"] < 1e-3
    assert tail["effective_sample_size"] > 1.0
    assert tail["rank_probability_calibrated"] is False

    # Contract v1.1 practical tolerance: 1098% / 99.5% / 100.2% must qualify; 900% must reject.
    snaps = [
        {
            "player_ownership_sum": 1098.0,
            "captain_ownership_sum": 99.5,
            "vice_ownership_sum": 100.2,
            "predicted_winning_score": 820.0,
            "actual_winning_score": 835.0,
            "players": [{"predicted_mean": 45.0, "p10": 15.0, "p90": 85.0, "actual_points": 52.0}],
        }
        for _ in range(20)
    ] + [{"player_ownership_sum": 900.0}]
    cal = calibrate_contest_v1_1(snaps)
    assert cal["qualifying_contests"] == 20
    assert cal["rejected_contests"] == 1
    assert cal["p10_p90_coverage"] == 1.0
    assert cal["winning_score_mae"] == 15.0
    assert cal["full_fantasy_calibrated"] is False  # coverage 1.0 > 0.92 upper bound

def test_valid_portfolio_xi_allows_hero11_rank1_formations():
    from gl_engine.intelligence.hidden_gems import _valid_portfolio_xi

    # 1 WK + 2 BAT + 5 AR + 3 BOWL (e.g., 91.5 Cr SA-W vs IND-W Rank 1)
    rows_5ar = (
        [{"side": "A", "role": "WK", "credits": 8.0}]
        + [{"side": "A", "role": "BAT", "credits": 8.5}, {"side": "B", "role": "BAT", "credits": 8.0}]
        + [{"side": "A", "role": "AR", "credits": 9.0}] * 3
        + [{"side": "B", "role": "AR", "credits": 8.5}] * 2
        + [{"side": "B", "role": "BOWL", "credits": 7.5}] * 3
    )
    assert _valid_portfolio_xi(list(range(11)), rows_5ar, {"credit_budget": 100.0, "max_per_side": 7}) is True

    # 1 WK + 2 BAT + 3 AR + 5 BOWL (e.g., 88.0 Cr SCO vs STA Rank 1)
    rows_5bowl = (
        [{"side": "A", "role": "WK", "credits": 6.5}]
        + [{"side": "A", "role": "BAT", "credits": 9.0}, {"side": "A", "role": "BAT", "credits": 8.5}]
        + [{"side": "B", "role": "AR", "credits": 8.5}] * 3
        + [{"side": "B", "role": "BOWL", "credits": 7.5}] * 3
        + [{"side": "A", "role": "BOWL", "credits": 8.0}] * 2
    )
    assert _valid_portfolio_xi(list(range(11)), rows_5bowl, {"credit_budget": 100.0, "max_per_side": 7}) is True