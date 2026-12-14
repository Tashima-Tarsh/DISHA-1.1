import json
from pathlib import Path

from gl_engine.complete_events import apply_event, scorecard_fantasy
from gl_engine.intelligence.event_model import extract_event


def test_real_cricsheet_event_and_fantasy_reconstruction():
    path = Path("data/cricsheet/matches/1082591.json")
    if not path.exists():
        import pytest
        pytest.skip("Historical fixture not present")
    doc = json.loads(path.read_text())
    registry = doc["info"]["registry"]["people"]
    card = {}
    count = 0
    for innings in doc["innings"]:
        team = innings["team"]
        order = list(doc["info"]["players"][team])
        for over in innings["overs"]:
            for row in over["deliveries"]:
                event = extract_event(row, registry)
                assert event["supported"]
                apply_event(card, event, batter=registry[row["batter"]], bowler=registry[row["bowler"]],
                            batting_order=order, batting_team=team, bowling_team="opposition")
                count += 1
    assert count == 248
    assert sum(stats["catches"] for stats in card.values()) == 9
    assert sum(stats["run_outs"] for stats in card.values()) == 2
    assert len(card) == 22
    assert scorecard_fantasy(card)["rule_version"] == "dream11_published_2026_10_27"
