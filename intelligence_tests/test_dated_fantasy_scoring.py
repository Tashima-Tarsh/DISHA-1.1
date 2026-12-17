import pytest

from gl_engine.official_scoring import RULE_VERSION, score_official
from gl_engine.complete_events import scorecard_fantasy


def test_published_t20_and_odi_profiles_are_distinct():
    common = dict(runs=30, fours=2, sixes=1, balls_faced=20, wickets=0,
                  overs_bowled=0, is_playing=True, role="BAT")
    t20 = score_official(match_format="T20", **common)
    odi = score_official(match_format="ODI", **common)
    assert t20["rule_version"] == RULE_VERSION == "dream11_published_2026_12_03"
    assert t20["base_points"] == 54
    assert odi["base_points"] == 58
    assert t20["breakdown"]["batting"] != odi["breakdown"]["batting"]


def test_no_ball_boundary_does_not_require_an_extra_legal_ball():
    result = score_official(match_format="T20", runs=10, fours=1, sixes=1, balls_faced=1, is_playing=True)
    assert result["base_points"] == 24


def test_captain_vice_and_direct_runout_attribution():
    result = score_official(match_format="ODI", runs=0, wickets=0, catches=3,
                            run_outs_direct=1, run_outs_indirect=1, is_playing=True, is_captain=True)
    assert result["base_points"] == 4 + 24 + 4 + 12 + 6
    assert result["total_points"] == result["base_points"] * 2
    with pytest.raises(ValueError, match="Captain and vice"):
        score_official(match_format="T20", is_captain=True, is_vice_captain=True)


def test_odi_scorecard_uses_odi_rules_not_t20_defaults():
    stats = {"p": {"runs": 30, "fours": 2, "sixes": 1, "balls": 20}}
    result = scorecard_fantasy(stats, participation={"p": True}, roles={"p": "BAT"}, match_format="ODI")
    assert result["player_points"]["p"] == 58


def test_unknown_participant_or_role_fails_closed():
    with pytest.raises(ValueError, match="Missing participation"):
        scorecard_fantasy({"p": {"runs": 1}}, participation={}, roles={"p": "BAT"})


@pytest.mark.parametrize("fmt",["T20","ODI"])
def test_explicit_zero_event_appearance_is_scored(fmt):
    result=scorecard_fantasy({"a":{"runs":1}},participation={"a":True,"b":True,"reserve":False},
                             roles={"a":"BAT","b":"BOWL","reserve":"WK"},match_format=fmt)
    assert result["player_points"]=={"a":5.0,"b":4.0}
    assert result["unverified_participants_excluded"]==["reserve"]
    with pytest.raises(ValueError,match="role evidence"):
        scorecard_fantasy({},participation={"b":True},roles={},match_format=fmt)
    with pytest.raises(ValueError,match="boolean"):
        scorecard_fantasy({},participation={"b":1},roles={"b":"BAT"},match_format=fmt)
