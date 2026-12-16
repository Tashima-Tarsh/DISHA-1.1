"""Regressions for observed replay accounting, independent of live services."""
from copy import deepcopy

from gl_engine.historical_replay import replay_match


def ball(runs=0, extras=None):
    extras = extras or {}
    return {"batter": "a", "non_striker": "b", "bowler": "c",
            "runs": {"batter": runs, "extras": sum(extras.values()), "total": runs + sum(extras.values())},
            "extras": extras}


def match(deliveries):
    return {"info": {"match_type": "T20", "balls_per_over": 6,
                     "teams": ["A", "B"], "players": {"A": ["a", "b"], "B": ["c", "d"]},
                     "registry": {"people": {p: p for p in "abcd"}}},
            "innings": [{"team": "A", "overs": [{"over": 0, "deliveries": deliveries}]}]}


def test_incomplete_scoreless_over_is_not_maiden():
    result = replay_match(match([ball() for _ in range(3)]))
    assert result["innings"][0]["legal_balls"] == 3
    assert result["players"]["c"]["maidens"] == 0


def test_maiden_requires_complete_legal_set_and_zero_bowler_runs():
    completed = replay_match(match([ball() for _ in range(5)] + [ball(extras={"byes": 1})]))
    assert completed["innings"][0]["runs"] == 1
    assert completed["players"]["c"]["maidens"] == 1
    with_wide = replay_match(match([ball() for _ in range(6)] + [ball(extras={"wides": 1})]))
    assert with_wide["innings"][0]["legal_balls"] == 6
    assert with_wide["players"]["c"]["maidens"] == 0


def test_optional_facts_preserve_illegal_ball_sequence_and_source_data():
    doc = match([ball(extras={"wides": 1}), ball(runs=2), ball(extras={"noballs": 1}), ball()])
    original = deepcopy(doc)
    plain = replay_match(doc)
    recorded = replay_match(doc, include_delivery_facts=True)
    facts = recorded.pop("delivery_facts")
    assert recorded.pop("delivery_facts_scope") == "REGULAR_INNINGS_OBSERVED_DELIVERIES_ONLY"
    assert recorded == plain and doc == original
    assert [f["source_sequence"] for f in facts] == [1, 2, 3, 4]
    assert [f["legal_balls_before"] for f in facts] == [0, 0, 1, 1]
    assert [f["legal_balls_after"] for f in facts] == [0, 1, 1, 2]
    assert [f["delivery_runs_after"] for f in facts] == [1, 3, 4, 4]
    assert facts[2]["extras"] == {"noballs": 1}


def test_recorded_fact_is_not_alias_of_source():
    doc = match([ball()])
    result = replay_match(doc, include_delivery_facts=True)
    result["delivery_facts"][0]["runs"]["batter"] = 100
    assert doc["innings"][0]["overs"][0]["deliveries"][0]["runs"]["batter"] == 0
