import json
from pathlib import Path

import pytest

from gl_engine.complete_events import scorecard_fantasy
from gl_engine.historical_replay import replay_match
from gl_engine.format_rules import replay_rules, score_format


def test_replay_fantasy_matches_canonical_odi_scorer():
    doc = json.loads(Path("tests/fixtures/replay/odis_male.json").read_text())
    ids = list(doc["info"]["registry"]["people"].values())
    roles = {pid: "BAT" for pid in ids}
    participation = {pid: True for pid in ids}
    replay = replay_match(doc, participation=participation, roles=roles)
    canonical = scorecard_fantasy(replay["players"], participation=participation, roles=roles,
                                 match_format=score_format(replay_rules(doc["info"])))
    assert replay["fantasy_points"] == canonical["player_points"]


def test_hundred_replay_does_not_silently_use_t20_fantasy_rules():
    doc = json.loads(Path("tests/fixtures/replay/hnd_male.json").read_text())
    ids = list(doc["info"]["registry"]["people"].values())
    replay = replay_match(doc, participation={pid: True for pid in ids}, roles={pid: "BAT" for pid in ids})
    assert replay["format"] == "HUNDRED"
    assert replay["fantasy_points"] is None
    with pytest.raises(ValueError, match="not verified"):
        score_format(replay_rules(doc["info"]))
