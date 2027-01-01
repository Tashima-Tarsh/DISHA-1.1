"""Regression tests for role-safe rookie bowler inclusion (no hardcoded names)."""
import pytest

from gl_engine.intelligence.opportunity_roles import include_unseen_role_bowlers


def test_zero_history_bowl_rookie_is_included_with_median_bowl_weight():
    # Mirrors generic shape: 2 part-time ARs + 3 observed BOWLs + 1 debutant BOWL + 5 non-bowlers
    ids = ["wk", "bat1", "bat2", "bat3", "bat4", "ar_pt1", "ar_pt2", "pacer1", "pacer2", "pacer3", "rookie_bowl"]
    roles = {
        "wk": "WK",
        "bat1": "BAT",
        "bat2": "BAT",
        "bat3": "BAT",
        "bat4": "BAT",
        "ar_pt1": "AR",
        "ar_pt2": "AR",
        "pacer1": "BOWL",
        "pacer2": "BOWL",
        "pacer3": "BOWL",
        "rookie_bowl": "BOWL",
    }
    weights = [0.0, 0.0, 0.0, 0.0, 0.0, 3.3, 7.4, 20.0, 23.0, 26.0, 0.0]

    selected, chosen_w, added = include_unseen_role_bowlers(ids, roles, weights)

    assert "rookie_bowl" in selected
    assert added == ["rookie_bowl"]
    # Median of observed BOWL weights [20.0, 23.0, 26.0] is 23.0
    assert chosen_w[selected.index("rookie_bowl")] == pytest.approx(23.0)
    # Non-bowlers with zero history are NEVER added
    assert not ({"wk", "bat1", "bat2", "bat3", "bat4"} & set(selected))
    # Rookie share stops part-timers from absorbing 100% of missing overs
    total = sum(chosen_w)
    assert (chosen_w[selected.index("ar_pt1")] + chosen_w[selected.index("ar_pt2")]) / total < 0.12


def test_falls_back_to_all_positive_median_when_no_observed_bowl():
    ids = ["ar1", "ar2", "rookie_bowl", "bat1"]
    roles = {"ar1": "AR", "ar2": "AR", "rookie_bowl": "BOWL", "bat1": "BAT"}
    weights = [10.0, 20.0, 0.0, 0.0]

    selected, chosen_w, added = include_unseen_role_bowlers(ids, roles, weights)

    assert added == ["rookie_bowl"]
    assert chosen_w[selected.index("rookie_bowl")] == pytest.approx(15.0)


def test_does_not_fabricate_when_all_weights_zero():
    ids = ["bat1", "rookie_bowl"]
    roles = {"bat1": "BAT", "rookie_bowl": "BOWL"}
    selected, chosen_w, added = include_unseen_role_bowlers(ids, roles, [0.0, 0.0])
    assert selected == []
    assert chosen_w == []
    assert added == []


def test_rejects_mismatched_lengths():
    with pytest.raises(ValueError):
        include_unseen_role_bowlers(["a", "b"], {"a": "BOWL"}, [1.0])
