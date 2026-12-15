import json
from io import BytesIO

import numpy as np
import pytest

from gl_engine.intelligence import research_records as records
from gl_engine.intelligence.lineup_research import optimize
from gl_engine.intelligence.research_execution import fantasy_summary


class Conflict(Exception):
    response = {"Error": {"Code": "PreconditionFailed"}}


class Store(dict):
    def put_object(self, **kw):
        assert kw["IfNoneMatch"] == "*"
        if kw["Key"] in self:
            raise Conflict()
        self[kw["Key"]] = kw["Body"]

    def get_object(self, **kw):
        return {"Body": BytesIO(self[kw["Key"]])}


def inputs():
    players = [dict(id=str(i), name=f"Player {i}") for i in range(22)]
    result = dict(player_ids=[p["id"] for p in reversed(players)], rule_version="unit",
                  samples=np.arange(88).reshape(4, 22))
    return result, [players[:11], players[11:]]


@pytest.mark.parametrize("mode", ["GL", "SL"])
def test_private_analysis_lineup_roundtrip(mode):
    result, sides = inputs()
    report = fantasy_summary(result, sides)
    assert report["players"][0]["side"] == "B"
    assert report["players"][0]["mean"] == 33
    assert report["rank_probability"] is None and report["research_only"]
    pool = [dict(id=p["id"], role=("WK", "BAT", "AR", "BOWL")[i % 4], credits=8,
                 ownership=20, side=p["side"], source="unit") for i, p in enumerate(report["players"])]
    rules = dict(credit_budget=100, max_per_side=7, captain_multiplier=2, vice_multiplier=1.5,
                 role_limits={r: [1, 5] for r in ("WK", "BAT", "AR", "BOWL")}, source="unit")
    team = optimize(json.loads(json.dumps(report)), pool, rules, mode, 1)
    assert len(team["players"]) == 11 and team["credits"] == 88
    assert all(sum(p[k] for p in team["players"]) == 1 for k in ("captain", "vice_captain"))
    assert team["modeled_partial_score_variance"] > 0
    store = Store()
    owner = "12345678-1234-1234-1234-123456789abc"
    args = (store, "bucket", owner, "team", "fixture", dict(pool=pool, rules=rules, mode=mode), team)
    first = records.save(*args)
    assert first == records.save(*args) and len(store) == 1
    assert records.load(store, "bucket", owner, first["record_id"])["report"] == team
    with pytest.raises(KeyError):
        records.load(store, "bucket", "a" + owner[1:], first["record_id"])


def test_wrong_player_binding_rejected():
    result, sides = inputs()
    result["player_ids"][1] = result["player_ids"][0]
    with pytest.raises(ValueError, match="aligned"):
        fantasy_summary(result, sides)
