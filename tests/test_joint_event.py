"""Joint delivery outcomes preserve runs, extras and dismissal information."""
from collections import Counter

import pytest

from gl_engine.intelligence.event_model import DISMISSALS
from gl_engine.intelligence.joint_event import JointEvent, empirical_outcome_distribution


def registry():
    return {name: name + "-id" for name in ("a", "b", "c", "keeper")}


def test_compound_no_ball_run_and_run_out_is_one_joint_event():
    raw = {
        "batter": "a", "non_striker": "b", "bowler": "c",
        "runs": {"batter": 4, "extras": 1, "total": 5},
        "extras": {"noballs": 1},
        "wickets": [{"kind": "run out", "player_out": "b", "fielders": [{"name": "keeper"}]}],
    }
    event = JointEvent.from_cricsheet(raw, registry())
    assert event.batter_runs == 4
    assert event.extras_by_type == {"noballs": 1}
    assert event.total_runs == 5
    assert event.legal is False
    assert event.free_hit_next is True
    assert event.dismissals[0]["player_out"] == "b-id"
    assert event.dismissals[0]["fielders"][0]["id"] == "keeper-id"
    assert event.outcome_vector["four_runs"] == 1
    assert event.outcome_vector["no_ball"] == 1
    assert event.outcome_vector["dismissal"] == 1
    assert event.outcome_vector["other_extras"] == 0


def test_byes_legbyes_penalty_and_wides_use_other_extras_without_double_counting():
    for kind in ("byes", "legbyes", "penalty"):
        event = JointEvent.from_cricsheet({
            "batter": "a", "non_striker": "b", "bowler": "c",
            "runs": {"batter": 0, "extras": 2, "total": 2},
            "extras": {kind: 2},
        }, registry())
        assert event.outcome_vector["other_extras"] == 1
        assert event.outcome_vector["wide"] == 0
        assert event.total_runs == 2


def test_nonstriker_run_out_retains_batter_runs_and_bowler_credit_is_separate():
    raw = {
        "batter": "a", "non_striker": "b", "bowler": "c",
        "runs": {"batter": 1, "extras": 0, "total": 1},
        "wickets": [{"kind": "run out", "player_out": "b", "fielders": [{"name": "c"}]}],
    }
    event = JointEvent.from_cricsheet(raw, registry())
    assert event.bowler_credited_dismissal is False
    assert event.outcome_vector["one_run"] == 1
    assert event.outcome_vector["dismissal"] == 1
    caught = JointEvent.from_cricsheet({
        "batter": "a", "non_striker": "b", "bowler": "c",
        "runs": {"batter": 0, "extras": 0, "total": 0},
        "wickets": [{"kind": "caught", "player_out": "a", "fielders": [{"name": "c"}]}],
    }, registry())
    assert caught.bowler_credited_dismissal is True
    assert caught.dismissals[0]["kind"] in DISMISSALS


def test_joint_event_rejects_impossible_accounting_and_invalid_wickets():
    with pytest.raises(ValueError, match="runs"):
        JointEvent.from_cricsheet({
            "batter": "a", "non_striker": "b", "bowler": "c",
            "runs": {"batter": 1, "extras": 1, "total": 1},
        }, registry())
    with pytest.raises(ValueError, match="player_out"):
        JointEvent.from_cricsheet({
            "batter": "a", "non_striker": "b", "bowler": "c",
            "runs": {"batter": 0, "extras": 0, "total": 0},
            "wickets": [{"kind": "bowled", "player_out": "b"}],
        }, registry())


def test_empirical_distribution_reports_marginals_and_compound_frequency():
    rows = [
        {"batter": "a", "non_striker": "b", "bowler": "c",
         "runs": {"batter": 0, "extras": 1, "total": 1}, "extras": {"wides": 1}},
        {"batter": "a", "non_striker": "b", "bowler": "c",
         "runs": {"batter": 0, "extras": 2, "total": 2}, "extras": {"noballs": 1, "byes": 1}},
    ]
    events = [JointEvent.from_cricsheet(row, registry()) for row in rows]
    report = empirical_outcome_distribution(events)
    assert report["marginal_probabilities"]["wide"] == 0.5
    assert report["marginal_probabilities"]["no_ball"] == 0.5
    assert report["marginal_probabilities"]["other_extras"] == 0.5
    # Wide and no-ball/bye each have only one named non-batter component.
    assert report["compound_delivery_frequency"] == 0.0
    assert sum(report["joint_event_probabilities"].values()) == 1.0
    assert report["observations"] == 2
    assert Counter(report["marginal_probabilities"]) == Counter({
        "dot_ball": 1.0, "one_run": 0.0, "two_runs": 0.0, "three_runs": 0.0,
        "four_runs": 0.0, "six_runs": 0.0, "dismissal": 0.0,
        "wide": 0.5, "no_ball": 0.5, "other_extras": 0.5,
    })
