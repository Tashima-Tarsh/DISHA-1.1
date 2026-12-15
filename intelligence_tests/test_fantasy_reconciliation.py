import json
from pathlib import Path

from gl_engine.complete_events import scorecard_fantasy
from gl_engine.historical_replay import replay_match


def test_replay_fantasy_matches_canonical_scorer_for_hundred_and_odi():
    for name in ("hnd_male", "odis_male"):
        doc = json.loads(Path(f"tests/fixtures/replay/{name}.json").read_text())
        ids = list(doc["info"]["registry"]["people"].values())
        roles = {pid: "BAT" for pid in ids}
        participation = {pid: True for pid in ids}
        replay = replay_match(doc, participation=participation, roles=roles)
        from gl_engine.format_rules import replay_rules, score_format
        canonical = scorecard_fantasy(replay["players"], participation=participation, roles=roles,
                                     match_format=score_format(replay_rules(doc["info"])))
        assert replay["fantasy_points"] == canonical["player_points"]
