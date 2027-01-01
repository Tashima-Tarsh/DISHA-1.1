import json
from datetime import date

import pytest

from gl_engine.intelligence import research_execution
from gl_engine.intelligence.research_execution import execute_research


class S3:
    def __init__(self, documents):
        self.documents = documents
    def get_object(self, Bucket, Key):
        return {"Body": _Body(self.documents[Key])}
    def list_objects_v2(self, Bucket, Prefix, MaxKeys):
        return {"Contents": []}


class _Body:
    def __init__(self, value):
        self.value = value
    def read(self):
        return self.value
def fixture(fmt="ODI"):
    people = {f"p{i}": f"id{i:02d}" for i in range(22)}
    return {"info": {"match_type": fmt, "gender": "female", "overs": 50 if fmt == "ODI" else 20,
                     "balls_per_over": 6, "dates": ["2026-01-01"], "venue": "Test",
                     "teams": ["A", "B"], "players": {"A": list(people)[:11], "B": list(people)[11:]},
                     "registry": {"people": people}, "toss": {"winner": "B", "decision": "field"},
                     "outcome": {"winner": "A"}}, "innings": []}


def test_odi_toss_and_scope_binding(monkeypatch):
    doc = fixture()
    monkeypatch.setattr(research_execution, "load_model_from_s3", lambda *args: type("Model", (), {
        "match_format": "ODI", "artifact": {"gender": "female", "archive_sha256": "same"}})())
    monkeypatch.setattr(research_execution, "load_evidence_from_s3", lambda *args: type("Evidence", (), {
        "data": {"as_of": "2025-12-01", "archive_sha256": "same"},
        "opportunities": lambda self, ids, opponents, all_observed_innings=False: (
            (_ for _ in ()).throw(AssertionError("Expected all observed innings")) if not all_observed_innings
            else ([0.0] * len(ids), [1.0 / len(ids)] * len(ids)))})())
    class Simulator:
        def __init__(self, **kwargs):
            assert kwargs["match_format"] == "ODI"
        def simulate_match_samples(self, a, b, **kwargs):
            ids = [p["id"] for p in a + b]
            assert [p["id"] for p in a] == [f"id{i:02d}" for i in range(11)]
            return {"player_ids": ids, "samples": [[0.0] * 22], "rule_version": "test",
                    "traces": [({"runs": 150, "legal_balls": 300}, {"runs": 140, "legal_balls": 299})], "coverage": {}}
    monkeypatch.setattr(research_execution, "BallByBallGenerativeSimulator", Simulator)
    monkeypatch.setattr(research_execution, "PopulationColdStart", lambda *args, **kwargs: type("Fallback", (), {
        "require_coverage": lambda self, a, b: None})())
    monkeypatch.setattr(research_execution.CricketEvidenceWarehouse, "retrieve", lambda self, **kwargs: {"counts": {"eligible_matches": 1}})
    result = execute_research(S3({"fixture.json": json.dumps(doc)}), "bucket", {
        "fixture": "fixture.json", "model_key": "model.json", "evidence_key": "evidence.json",
        "forecast_cutoff": "2026-01-01", "n_sims": 1}, "owner")
    assert result["predictions"]["mean_team_totals"] == [150.0, 140.0]


def test_adjusted_fixture_requires_explicit_validated_model(monkeypatch):
    doc = fixture()
    doc["info"]["outcome"]["method"] = "DLS"
    with pytest.raises(ValueError, match="DLS"):
        execute_research(S3({"fixture.json": json.dumps(doc)}), "bucket", {
            "fixture": "fixture.json", "model_key": "model.json", "evidence_key": "evidence.json",
            "forecast_cutoff": "2026-01-01"}, "owner")
