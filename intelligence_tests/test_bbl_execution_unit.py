from datetime import date
from io import BytesIO
import json

import numpy as np

import gl_engine.intelligence.bbl_execution as execution


class Model:
    index = {"batter=" + str(i): i for i in range(22)}
    artifact = {"version": "test", "status": "research", "gender": "male", "as_of": "2020-01-01", "train_end": "2019-01-01", "calibration_end": "2020-01-01", "archive_sha256": "a" * 64, "counts": {"deliveries": 100, "players": 22}}
    match_format = "T20"
    contextual = False

    def __call__(self, **kwargs):
        return np.array([.4, .3, .05, .01, .08, .03, .05, .06, .02])


class S3:
    def __init__(self, players, match):
        self.players = players
        self.match = match

    def get_object(self, *, Bucket, Key):
        if Key.endswith("players.json"):
            value = self.players
        elif Key.endswith("deliveries.json"):
            value = [{"match_id": "prior", "batter_id": "0", "bowler_id": "11", "batter": "A",
                      "runs": {"batter": 1, "extras": 0, "total": 1}, "over": 0, "powerplay": "POWERPLAY",
                      "venue": "Test Oval", "super_over": False, "wickets": []}]
        elif Key.endswith("evidence.json"):
            value = {"match_index": [{"match_id": "prior", "date": "2020-01-01", "sha256": "a" * 64},
                                      {"match_id": self.match["match_id"], "date": self.match["date"], "sha256": "b" * 64}],
                     "matches": 2, "status": "research"}
        else:
            raise ValueError(Key)
        return {"Body": BytesIO(json.dumps(value).encode())}


def test_executor_preserves_bbl_fixture_identity_and_research_status(monkeypatch):
    ids = [str(i) for i in range(22)]
    match = {"match_id": "1324624", "date": "2022-12-13", "teams": ["A", "B"],
             "toss": {"winner": "A", "decision": "bat"}, "venue": "Test Oval",
             "squads": {"A": ids[:11], "B": ids[11:]}}
    monkeypatch.setattr(execution, "read_bbl", lambda *args, **kwargs: {"match": match} if "match_id" in kwargs else {"record": {}})
    monkeypatch.setattr(execution, "model_metadata", lambda model: {"version": "test", "status": "research"})
    players = {pid: {"identity": {"unique_name": "Player " + pid}} for pid in ids}

    class Evidence:
        data = {"as_of": "2020-01-01", "players": {pid: {"bowl_innings": 1, "legal_balls": 24} for pid in ids}}

    result = execution.execute_historical(S3(players, match), bucket="bucket", evidence_key="prefix/evidence.json",
        match_id="1324624", model=Model(), identity_evidence=Evidence(), before=date(2022, 12, 13), n_sims=2)
    assert result["match_id"] == "1324624"
    assert result["research_only"] is True
    assert result["source_evidence"]["cutoff"] == "2022-12-13"
    assert len(result["players"]) == 22
    assert len(result["trajectories"]["team_totals"]["A"]) == 2
    assert result["scientific"]["conditional_team_total_model"].startswith("REJECTED")
