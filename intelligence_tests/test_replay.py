import json
from datetime import date, timedelta
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

import pytest

from gl_engine.intelligence.replay import observed, participants, prior


def opener():
    with ZipFile(Path(__file__).parents[1] / "data/cricsheet/ipl_json.zip") as z:
        return json.loads(z.read("335982.json"))


def test_raw_scorecard_retains_all_extras_and_actual_wickets():
    first, second = opener()["innings"]
    assert observed(first) == {"runs": 222, "wickets": 3, "legal_balls": 120}
    assert observed(second) == {"runs": 82, "wickets": 10, "legal_balls": 91}


def test_replay_does_not_infer_attack_from_current_innings():
    doc = opener()
    with pytest.raises(ValueError, match="historical bowlers"):
        participants(doc["info"], {}, Counter())


def test_roster_order_does_not_reveal_batting_order():
    doc = opener()
    positions, workload = defaultdict(list), Counter()
    created = date.fromisoformat(doc["meta"]["created"])
    with pytest.raises(ValueError, match="unavailable"):
        prior(doc, positions, workload, created)
    assert not positions and not workload
    prior(doc, positions, workload, created + timedelta(days=1))
    info = doc["info"]
    original = participants(info, positions, workload)
    assert original[0] == [inning["team"] for inning in doc["innings"]]
    for names in info["players"].values():
        names.reverse()
    assert original == participants(info, positions, workload)
