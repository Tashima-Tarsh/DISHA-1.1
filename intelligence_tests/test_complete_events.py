from gl_engine.complete_events import apply_event, scorecard_fantasy
from gl_engine.intelligence.event_model import extract_event


def event(runs, extra=None, wickets=None):
    if isinstance(extra, list):
        extra, wickets = None, extra
    return extract_event({"runs": runs, "extras": extra or {}, "wickets": wickets or {}},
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
                batter="b", bowler="c", batting_order=order, batting_team="A", bowling_team="B")
    assert card["c"]["run_outs"] == 1
    assert card["c"]["wickets"] == 1
    apply_event(card, event({"batter": 0, "extras": 0, "total": 0},
                            [{"kind": "stumped", "player_out": "c", "fielders": [{"name": "keeper"}]}]),
                batter="c", bowler="c", batting_order=order, batting_team="A", bowling_team="B")
    assert card["keeper"]["stumpings"] == 1
    assert scorecard_fantasy(card)["rule_version"]


def test_illegal_delivery_and_odd_run_strike_rotation():
    card = {}
    order = ["a", "b"]
    apply_event(card, event({"batter": 0, "extras": 1, "total": 1}, {"noballs": 1}),
                batter="a", bowler="c", batting_order=order, batting_team="A", bowling_team="B")
    assert card["a"]["balls"] == 0 and card["c"]["legal_balls"] == 0
    apply_event(card, event({"batter": 1, "extras": 0, "total": 1}),
                batter="a", bowler="c", batting_order=order, batting_team="A", bowling_team="B")
    assert order == ["b", "a"]
