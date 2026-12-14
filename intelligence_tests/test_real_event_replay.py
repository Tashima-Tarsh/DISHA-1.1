import json
from pathlib import Path

import pytest

from gl_engine.intelligence.event_model import extract_event


def test_real_cricsheet_identity_and_event_extraction():
    path = Path("data/cricsheet/matches/1082591.json")
    if not path.exists():
        pytest.skip("Historical fixture not present")
    doc = json.loads(path.read_text())
    registry = doc["info"]["registry"]["people"]
    count = 0
    with pytest.raises(KeyError):
        for innings in doc["innings"]:
            for over in innings["overs"]:
                for row in over["deliveries"]:
                    event = extract_event(row, registry)
                    assert event["supported"]
                    for dismissal in event["dismissals"]:
                        for fielder in dismissal["fielders"]:
                            registry[fielder["name"]]
                    count += 1
    assert count > 0
