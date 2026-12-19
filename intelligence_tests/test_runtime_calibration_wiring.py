import hashlib
import importlib.util
import io
import json
from pathlib import Path

import pytest


def _load_handler(monkeypatch, store):
    monkeypatch.setenv("DATA_BUCKET", "test-bucket")
    monkeypatch.setenv("ARCHIVE_SHA", "a" * 64)
    monkeypatch.setattr("boto3.client", lambda service: store)
    spec = importlib.util.spec_from_file_location("runtime_calibration_test",
        Path(__file__).resolve().parents[1] / "infra/aws/research_runtime_handler.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_matchday_handler_wires_all_calibration_artifacts(monkeypatch, tmp_path):
    artifacts = {
        "shrinkage.json": json.dumps({"version": "test"}).encode(),
        "dispersion.json": json.dumps({"version": "test"}).encode(),
        "team-total.json": json.dumps({"target": "team_total"}).encode(),
        "wickets.json": json.dumps({"target": "wickets"}).encode(),
    }

    class Store:
        def download_file(self, bucket, key, filename):
            Path(filename).write_bytes(b"{}")

        def get_object(self, Bucket, Key):
            return {"Body": io.BytesIO(artifacts[Key])}

    module = _load_handler(monkeypatch, Store())
    monkeypatch.setattr(module, "load_model", lambda path: type("Model", (), {"artifact": {"archive_sha256": "b" * 64}})())
    monkeypatch.setattr(module, "load_evidence", lambda path: type("Evidence", (), {"data": {"archive_sha256": "c" * 64}})())
    manifest = {"model": {"archive_sha256": "b" * 64, "as_of": "2020-01-01"},
                "evidence": {"archive_sha256": "c" * 64}}
    monkeypatch.setattr(module, "manifest", lambda gender, fmt: manifest)
    monkeypatch.setattr(module, "binding", lambda gender, fmt: ("male_T20", "registry/male/T20", manifest))
    captured = {}

    def analyze(*args, **kwargs):
        captured.update(kwargs)
        captured["files_exist"] = {
            "shrinkage": kwargs["fantasy_shrinkage_path"].exists(),
            "dispersion": kwargs["player_dispersion_path"].exists(),
            "match": [path.exists() for path in kwargs["match_calibration_paths"]],
        }
        return {"research_only": True, "players": []}

    monkeypatch.setattr(module, "analyze_fixture", analyze)
    monkeypatch.setattr(module.research_records, "save", lambda *args, **kwargs: {"record_id": "test"})
    monkeypatch.setattr(module.research_records, "owner_from_event", lambda event: "owner")
    fixture = {"match_id": "test", "match_date": "2026-12-15", "gender": "male", "format": "T20",
               "source": "test", "xi_confirmed": True, "batting_first_confirmed": True,
               "team_a": [{"id": str(i), "name": f"A{i}", "role": "BAT"} for i in range(11)],
               "team_b": [{"id": str(i + 11), "name": f"B{i}", "role": "BAT"} for i in range(11)]}
    digest = lambda key: hashlib.sha256(artifacts[key]).hexdigest()
    body = {
        "fixture": fixture, "simulations": 2, "seed": 42, "research_only": True,
        "competition": "BBL",
        "fantasy_shrinkage": {"s3_uri": "s3://test-bucket/shrinkage.json", "sha256": digest("shrinkage.json")},
        "player_dispersion": {"s3_uri": "s3://test-bucket/dispersion.json", "sha256": digest("dispersion.json"),
                              "source_sha256": "d" * 64},
        "match_calibration": {"artifacts": [
            {"target": "team_total", "s3_uri": "s3://test-bucket/team-total.json",
             "sha256": digest("team-total.json"), "source_sha256": "d" * 64},
            {"target": "wickets", "s3_uri": "s3://test-bucket/wickets.json",
             "sha256": digest("wickets.json"), "source_sha256": "d" * 64},
        ]},
    }
    response = module.handler({"httpMethod": "POST", "pathParameters": {"proxy": "matchday"},
                               "body": json.dumps(body)}, None)
    assert response["statusCode"] == 200, response
    assert captured["competition"] == "BBL"
    assert captured["fantasy_shrinkage_path"].name == "fantasy-shrinkage.json"
    assert captured["player_dispersion_path"].name == "player-dispersion.json"
    assert len(captured["match_calibration_paths"]) == 2
    assert captured["match_calibration_sha256s"] == [digest("team-total.json"), digest("wickets.json")]
    assert captured["match_calibration_source_sha256s"] == ["d" * 64, "d" * 64]
    assert captured["files_exist"] == {"shrinkage": True, "dispersion": True, "match": [True, True]}


def test_handler_rejects_calibration_digest_mismatch(monkeypatch, tmp_path):
    payload = b'{"version":"test"}'

    class Store:
        def get_object(self, Bucket, Key):
            return {"Body": io.BytesIO(payload)}

    module = _load_handler(monkeypatch, Store())
    with pytest.raises(ValueError, match="digest mismatch"):
        module._calibration_file(tmp_path, "x.json", {
            "s3_uri": "s3://test-bucket/x.json", "sha256": "0" * 64})
