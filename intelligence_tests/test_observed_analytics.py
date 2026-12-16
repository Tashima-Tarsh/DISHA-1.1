from copy import deepcopy

import pytest

from gl_engine.observed_analytics import chase_states, observed_player_statistics, similar_chases


def delivery(batter="A1", bowler="B1", runs=0, extras=None, wickets=None, non_boundary=False):
    extras = extras or {}
    return {"batter": batter, "non_striker": "A2", "bowler": bowler,
            "runs": {"batter": runs, "extras": sum(extras.values()), "total": runs + sum(extras.values()),
                     **({"non_boundary": True} if non_boundary else {})},
            "extras": extras, "wickets": wickets or []}


def scorecard(day="2024-01-01", target=None):
    first = [delivery(runs=4), delivery(runs=4, non_boundary=True), delivery(extras={"wides": 1}),
             delivery(extras={"noballs": 1}), delivery(extras={"byes": 2}),
             delivery(wickets=[{"kind": "run out", "player_out": "A1", "fielders": [{"name": "B2"}]}]),
             delivery(wickets=[{"kind": "caught and bowled", "player_out": "A1"}]),
             delivery(wickets=[{"kind": "caught", "player_out": "A2", "fielders": [{"name": "B2"}]},
                               {"kind": "run out", "player_out": "A1", "fielders": [{"name": "B2"}]}])]
    chase = [delivery(batter="B1", bowler="A1", runs=1), delivery(batter="B1", bowler="A1", runs=1),
             delivery(batter="B1", bowler="A1", runs=11)]
    second = {"team": "B", "overs": [{"over": 0, "deliveries": chase}]}
    if target is not None:
        second["target"] = {"runs": target}
    return {"info": {"dates": [day], "gender": "male", "match_type": "T20", "overs": 20,
                      "teams": ["A", "B"], "players": {"A": ["A1", "A2"], "B": ["B1", "B2"]},
                      "registry": {"people": {p: p.lower() for p in ("A1", "A2", "B1", "B2")}},
                      "event": {"name": "Example"}, "outcome": {"winner": "B"}},
            "innings": [{"team": "A", "overs": [{"over": 0, "deliveries": first}]}, second]}


def test_observed_accounting_separates_legal_balls_and_responsibilities():
    result = observed_player_statistics({"m1": scorecard()}, before="2024-01-02")
    a, b1, b2 = (result["players"][key] for key in ("a1", "b1", "b2"))
    assert a["batting"]["balls_faced"] == 7
    assert a["batting"]["runs"] == 8
    assert a["batting"]["fours"] == 1
    assert a["batting"]["dismissals"] == 3
    assert b1["bowling"]["legal_balls"] == 6
    assert b1["bowling"]["deliveries"] == 8
    assert b1["bowling"]["conceded"] == 10
    assert b1["bowling"]["wickets"] == 2
    assert b1["fielding"]["catches"] == 1
    assert b2["fielding"] == {"catches": 1, "stumpings": 0, "run_outs": 2}
    assert result["calibrated_forecast"] is False


def test_cutoff_and_scope_exclude_entire_dates_and_empty_result_is_explicit():
    same_day = scorecard("2024-01-02")
    later = scorecard("2024-01-03")
    result = observed_player_statistics({"m1": same_day, "m2": later}, before="2024-01-02", gender="female")
    assert result["matches"] == 0 and result["players"] == {}
    result = observed_player_statistics({"m1": same_day, "m2": later}, before="2024-01-03", gender="male", competition="Example")
    assert result["matches"] == 1


def test_chase_uses_pre_ball_state_and_declared_target():
    rows = chase_states({"m1": scorecard(target=12)}, before="2024-01-02")
    assert len(rows) == 3
    assert [(row["runs_needed"], row["balls_remaining"], row["innings_runs"]) for row in rows] == [(12, 120, 0), (11, 119, 1), (10, 118, 2)]
    assert rows[0]["target_source"] == "SOURCE_INNINGS_TARGET"
    assert rows[0]["won"] is True
    inferred = chase_states({"m1": scorecard()}, before="2024-01-02")
    assert inferred[0]["target"] == 13
    assert "NOT_OFFICIAL_ADJUSTMENT" in inferred[0]["target_source"]
    assert chase_states({"m1": scorecard()}, before="2024-01-01") == []


def test_similar_chases_is_deterministic_and_reports_uncertainty():
    rows = chase_states({"m1": scorecard(target=12)}, before="2024-01-02")
    query = dict(runs_needed=12, balls_remaining=120, wickets_in_hand=10, runs_tolerance=0, balls_tolerance=0, wickets_tolerance=0)
    result = similar_chases(rows, **query)
    assert result["observations"] == 1 and result["observed_win_rate"] == 1.0
    assert result["independent_matches"] == 1
    assert "NOT_COMPUTED" in result["uncertainty"]
    assert result == similar_chases(rows, **query)
    assert similar_chases(rows, runs_needed=999, balls_remaining=1, wickets_in_hand=1)["states"] == []

def test_adjusted_and_post_termination_chases_are_excluded_with_audit():
    adjusted = scorecard(target=1)
    adjusted["info"]["outcome"]["method"] = "D/L"
    assert chase_states({"m1": adjusted}, before="2024-01-02") == []
    report = chase_states({"m1": adjusted}, before="2024-01-02", include_exclusions=True)
    assert report["exclusions"]["ADJUSTED_RESULT_METHOD_NOT_ORDINARY_CHASE"] == 1
    invalid = scorecard(target=1)
    report = chase_states({"m1": invalid}, before="2024-01-02", include_exclusions=True)
    assert report["states"] == []
    assert report["exclusions"]["DELIVERY_AFTER_ORDINARY_TERMINATION"] == 1

def test_obstructing_field_is_a_dismissal_not_retirement():
    document = scorecard(target=100)
    first_delivery = document["innings"][0]["overs"][0]["deliveries"][0]
    first_delivery["wickets"] = [{"kind": "obstructing the field", "player_out": "A1", "fielders": []}]
    result = observed_player_statistics({"m1": document}, before="2024-01-02")
    assert result["players"]["a1"]["batting"]["dismissals"] == 4


def test_invalid_source_and_query_fail_closed():
    with pytest.raises(ValueError, match="reconcile"):
        bad = scorecard()
        bad["innings"][0]["overs"][0]["deliveries"][0]["runs"]["total"] = 999
        observed_player_statistics({"m1": bad}, before="2024-01-02")
    with pytest.raises(ValueError, match="Canonical"):
        bad = scorecard()
        bad["info"]["registry"]["people"] = {}
        observed_player_statistics({"m1": bad}, before="2024-01-02")
    with pytest.raises(ValueError):
        observed_player_statistics({"m1": scorecard()}, before="not-a-date")
    with pytest.raises(ValueError):
        similar_chases([], runs_needed=1, balls_remaining=1, wickets_in_hand=1, limit=0)
