import importlib.util
import json
from pathlib import Path

import pytest


def test_handler_uses_format_suffix_and_registry_prefix(monkeypatch):
    class Store:
        def download_file(self, bucket, key, filename):
            downloads.append((key, Path(filename).name))

    downloads = []
    monkeypatch.setenv("MODEL_INVENTORY_KEY", "inventory.json")
    spec = importlib.util.spec_from_file_location("handler_format_test", Path(__file__).resolve().parents[1] / "infra/aws/research_runtime_handler.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setenv("DATA_BUCKET", "bucket")
    monkeypatch.setenv("ARCHIVE_SHA", "a" * 64)
    monkeypatch.setattr("boto3.client", lambda service: Store())
    spec.loader.exec_module(module)
    fixture = {"match_id": "test", "match_date": "2026-12-15", "gender": "male", "format": "ODI",
               "source": "test", "xi_confirmed": True, "batting_first_confirmed": True,
               "team_a": [{"id": str(i), "name": f"P{i}"} for i in range(11)],
               "team_b": [{"id": str(i), "name": f"P{i}"} for i in range(11, 22)]}
    monkeypatch.setattr(module, "load_model", lambda path: type("Model", (), {"artifact": {"archive_sha256": "b" * 64}})())
    monkeypatch.setattr(module, "load_evidence", lambda path: type("Evidence", (), {"data": {"archive_sha256": "c" * 64}})())
    monkeypatch.setattr(module, "manifest", lambda gender, fmt: {"model": {"archive_sha256": "b" * 64, "as_of": "2020-01-01"},
        "evidence": {"archive_sha256": "c" * 64}})
    monkeypatch.setattr(module, "binding", lambda gender, fmt: ("male_ODI", "registry/male/ODI", module.manifest(gender, fmt)))
    monkeypatch.setattr(module, "analyze_fixture", lambda *args, **kwargs: {"research_only": True, "players": []})
    monkeypatch.setattr(module.research_records, "save", lambda *args, **kwargs: {"record_id": "test"})
    monkeypatch.setattr(module.research_records, "owner_from_event", lambda event: "owner")
    response = module.handler({"httpMethod": "POST", "pathParameters": {"proxy": "analyze"},
        "body": json.dumps({"fixture": fixture, "simulations": 2, "seed": 42, "research_only": True})}, None)
    assert response["statusCode"] == 200
    assert downloads == [("registry/male/ODI/model.json", "male-ODI.json"),
                         ("registry/male/ODI/evidence.json", "male-ODI-evidence.json")]
