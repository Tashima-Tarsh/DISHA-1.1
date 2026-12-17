import json
from pathlib import Path

from gl_engine.format_rules import replay_rules
from gl_engine.historical_replay import replay_match
from gl_engine.complete_events import scorecard_fantasy


def load_one(source):
    path = next(Path(source).glob("*.json"))
    return json.loads(path.read_text())


def test_hundred_uses_five_ball_sets_and_replays():
    doc = json.loads(Path("tests/fixtures/replay/hnd_male.json").read_text())
    rules = replay_rules(doc["info"])
    assert rules.match_format == "HUNDRED" and rules.balls_per_set == 5 and rules.sets_limit == 20
    result = replay_match(doc)
    assert result["format"] == "HUNDRED"
    assert all(item["legal_balls"] > 0 for item in result["innings"])
    assert sum(item["runs"] for item in result["innings"]) > 0


def test_odi_and_test_replay_paths():
    odi = json.loads(Path("tests/fixtures/replay/odis_male.json").read_text())
    assert replay_match(odi)["innings"]
    test = json.loads(Path("tests/fixtures/replay/tests_male.json").read_text())
    result = replay_match(test)
    assert result["format"] == "TEST"
    assert result["fantasy_points"] is None

def test_odi_replay_uses_odi_scoring_profile():
    odi = json.loads(Path("tests/fixtures/replay/odis_male.json").read_text())
    ids = list(odi["info"]["registry"]["people"].values())
    result = replay_match(odi, participation={pid: True for pid in ids}, roles={pid: "BAT" for pid in ids})
    assert result["fantasy_points"] is not None
    expected = scorecard_fantasy(result["players"], participation={pid: True for pid in ids},
                                 roles={pid: "BAT" for pid in ids}, match_format="ODI")
    assert result["fantasy_points"] == expected["player_points"]
    batter = max(result["players"], key=lambda pid: result["players"][pid]["runs"])
    assert result["fantasy_points"][batter] > 0


def test_unsupported_event_withholds_fantasy_reconstruction():
    doc = json.loads(Path("tests/fixtures/replay/hnd_male.json").read_text())
    doc["innings"][0]["overs"][0]["deliveries"][0]["wickets"] = [{"kind": "retired hurt", "player_out": doc["innings"][0]["overs"][0]["deliveries"][0]["non_striker"]}]
    ids = list(doc["info"]["registry"]["people"].values())
    result = replay_match(doc, participation={pid: True for pid in ids}, roles={pid: "BAT" for pid in ids})
    assert result["unsupported_events"]
    assert result["fantasy_points"] is None


def test_hundred_never_uses_t20_fantasy_profile():
    doc = json.loads(Path("tests/fixtures/replay/hnd_male.json").read_text())
    ids = list(doc["info"]["registry"]["people"].values())
    result = replay_match(doc, participation={pid: True for pid in ids}, roles={pid: "BAT" for pid in ids})
    assert result["fantasy_points"] is None
    assert result["fantasy_scoring_status"] in ("UNVERIFIED_FORMAT_PROFILE", "INSUFFICIENT_EVENT_EVIDENCE")
