import pytest

from gl_engine.complete_events import apply_event, scorecard_fantasy
from gl_engine.intelligence.event_model import extract_event


def event(runs, extra=None, wickets=None, non_boundary=False):
    if isinstance(extra, list):
        extra, wickets = None, extra
    return extract_event({"runs": {**runs, "non_boundary": non_boundary}, "extras": extra or {}, "wickets": wickets or {}},
                         {"a": "a", "b": "b", "c": "c", "keeper": "keeper"})


def test_catch_run_out_and_stumping_fielding_attribution():
    card = {}
    order = ["a", "b", "c", "d"]
    apply_event(card, event({"batter": 4, "extras": 0, "total": 4}), batter="a", bowler="c", batting_order=order,
                batting_team="A", bowling_team="B")
    apply_event(card, event({"batter": 0, "extras": 0, "total": 0},
                            [{"kind": "caught", "player_out": "a", "fielders": [{"name": "c"}]}]),
                batter="a", bowler="c", batting_order=order, batting_team="A", bowling_team="B")
    assert card["c"]["catches"] == 1
    assert card["c"]["wickets"] == 1
    apply_event(card, event({"batter": 0, "extras": 0, "total": 0},
                            [{"kind": "run out", "player_out": "b", "fielders": [{"name": "c"}]}]),
                batter="b", bowler="c", batting_order=order, batting_team="A", bowling_team="B",
                run_out_directness={"c": "direct"})
    assert card["c"]["run_outs_direct"] == 1
    assert card["c"]["wickets"] == 1
    apply_event(card, event({"batter": 0, "extras": 0, "total": 0},
                            [{"kind": "stumped", "player_out": "c", "fielders": [{"name": "keeper"}]}]),
                batter="c", bowler="c", batting_order=order, batting_team="A", bowling_team="B")
    assert card["keeper"]["stumpings"] == 1
    with pytest.raises(TypeError):
        scorecard_fantasy(card)


def test_bowler_runs_non_boundary_and_no_ball_strike_rotation():
    card = {}
    order = ["a", "b"]
    apply_event(card, event({"batter": 1, "extras": 1, "total": 2}, {"noballs": 1}),
                batter="a", bowler="c", batting_order=order, batting_team="A", bowling_team="B")
    assert order == ["b", "a"]
    assert card["c"]["conceded"] == 2
    apply_event(card, event({"batter": 0, "extras": 2, "total": 2}, {"byes": 2}),
                batter="b", bowler="c", batting_order=order, batting_team="A", bowling_team="B")
    assert card["c"]["conceded"] == 2
    assert order == ["b", "a"]
    apply_event(card, event({"batter": 4, "extras": 0, "total": 4}, non_boundary=True),
                batter="a", bowler="c", batting_order=order, batting_team="A", bowling_team="B")
    assert card["a"]["fours"] == 0


def test_caught_and_bowled_and_free_hit_safeguards():
    card = {}
    apply_event(card, event({"batter": 0, "extras": 0, "total": 0},
                            [{"kind": "caught and bowled", "player_out": "a"}]),
                batter="a", bowler="c", batting_order=["a", "b", "d"], batting_team="A", bowling_team="B")
    assert card["c"]["catches"] == 1
    with pytest.raises(ValueError, match="free hit"):
        apply_event(card, event({"batter": 0, "extras": 0, "total": 0},
                                [{"kind": "bowled", "player_out": "b"}]),
                    batter="b", bowler="c", batting_order=["b", "d"], batting_team="A", bowling_team="B",
                    free_hit_before=True)
    with pytest.raises(ValueError, match="direct/indirect"):
        apply_event(card, event({"batter": 0, "extras": 0, "total": 0},
                                [{"kind": "run out", "player_out": "b", "fielders": [{"name": "c"}]}]),
                    batter="b", bowler="c", batting_order=["b", "d"], batting_team="A", bowling_team="B")


def test_batter_balls_faced_and_bowler_legal_deliveries_are_distinct():
    card = {}
    order = ["a", "b"]
    for runs, extras in [
        ({"batter": 0, "extras": 1, "total": 1}, {"wides": 1}),
        ({"batter": 4, "extras": 1, "total": 5}, {"noballs": 1}),
        ({"batter": 0, "extras": 0, "total": 0}, {}),
    ]:
        apply_event(card, event(runs, extras), batter="a", bowler="c",
                    batting_order=order, batting_team="A", bowling_team="B")
    assert card["a"]["balls"] == 2
    assert card["c"]["legal_balls"] == 1
    assert card["a"]["runs"] == 4
    assert card["c"]["conceded"] == 6
