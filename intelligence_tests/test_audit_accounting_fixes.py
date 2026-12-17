import pytest

from gl_engine.intelligence.bbl_archive import add_batting, delivery_facts
from gl_engine.historical_replay import replay_match


def test_no_ball_faces_batter_but_is_not_a_legal_bowl():
    row = {"batter": "a", "non_striker": "b", "bowler": "c",
           "runs": {"batter": 0, "extras": 1, "total": 1}, "extras": {"noballs": 1}}
    stats = {"deliveries": 0, "legal_balls": 0, "runs": 0, "dots": 0, "fours": 0, "sixes": 0, "dismissals": 0}
    add_batting(stats, row, {}, delivery_facts(row))
    assert stats["deliveries"] == 1 and stats["legal_balls"] == 1


def test_retired_not_out_is_not_a_team_wicket():
    from intelligence_tests.test_result_labels import document
    match = document(0, 0)
    match["innings"][0]["overs"][0]["deliveries"][0]["wickets"] = [{"kind": "retired not out", "player_out": "a"}]
    assert replay_match(match)["innings"][0]["wickets"] == 0


def test_retired_out_counts_as_dismissal_without_bowler_credit():
    from intelligence_tests.test_result_labels import document
    match = document(0, 0)
    match["innings"][0]["overs"][0]["deliveries"][0]["wickets"] = [{"kind": "retired out", "player_out": "a"}]
    result = replay_match(match)
    assert result["innings"][0]["wickets"] == 1
    assert all(player["wickets"] == 0 for player in result["players"].values())
