import json
from pathlib import Path

from gl_engine.format_rules import replay_rules
from gl_engine.historical_replay import replay_match


def load_one(source):
    path = next(Path(source).glob("*.json"))
    return json.loads(path.read_text())


def test_hundred_uses_five_ball_sets_and_replays():
    doc = load_one("var/research/replay-fixtures")
    rules = replay_rules(doc["info"])
    assert rules.match_format == "HUNDRED" and rules.balls_per_set == 5 and rules.sets_limit == 20
    result = replay_match(doc)
    assert result["format"] == "HUNDRED"
    assert all(item["legal_balls"] > 0 for item in result["innings"])
    assert sum(item["runs"] for item in result["innings"]) > 0


def test_odi_and_test_replay_paths():
    odi = json.loads(Path("var/research/replay-fixtures/odis_male.json").read_text())
    assert replay_match(odi)["innings"]
    test = json.loads(Path("var/research/replay-fixtures/tests_male.json").read_text())
    result = replay_match(test)
    assert result["format"] == "TEST"
    assert result["fantasy_points"] is None
