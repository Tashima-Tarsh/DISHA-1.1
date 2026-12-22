import importlib.util
import json
from pathlib import Path

import pytest


def load_handler(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_BUCKET", "test-bucket")
    monkeypatch.setenv("ARCHIVE_SHA", "a" * 64)
    monkeypatch.setenv("MALE_MODEL_PREFIX", "models/v1/a/b/c/male")
    monkeypatch.setenv("FEMALE_MODEL_PREFIX", "models/v1/a/b/c/female")
    spec = importlib.util.spec_from_file_location("readiness_handler", Path("infra/aws/research_runtime_handler.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_readiness_is_public_but_private_workspace_requires_owner(monkeypatch, tmp_path):
    module = load_handler(monkeypatch, tmp_path)
    monkeypatch.setattr(module, "manifest", lambda gender, match_format: {"status": module.EXPECTED})
    result = module.handler({"httpMethod": "GET", "pathParameters": {"proxy": "readiness"}}, None)
    assert result["statusCode"] == 200
    private = module.handler({"httpMethod": "GET", "pathParameters": {"proxy": "workspace"}}, None)
    assert private["statusCode"] == 403


def test_readiness_reports_service_not_scientific_certification(monkeypatch, tmp_path):
    module = load_handler(monkeypatch, tmp_path)
    monkeypatch.setattr(module.research_records, "owner_from_event", lambda event: "user")
    calls=[]
    def resolve(gender, match_format):
        calls.append((gender, match_format))
        return {"status": module.EXPECTED}
    monkeypatch.setattr(module, "manifest", resolve)
    result = module.handler({"httpMethod": "GET", "pathParameters": {"proxy": "readiness"}}, None)
    body = json.loads(result["body"])
    assert result["statusCode"] == 200
    assert body["status"] == "GRAND_LEAGUE_ENGINE_READY"
    assert body["scientific_certification_required"] is False
    assert body["matchday_modes"] == {"pre_toss_preparation_requires_confirmed_xi": False, "final_lineup_requires_confirmed_participants_and_toss": True}
    assert body["rank_objective"] == {"primary": "RANK_ONE", "secondary": "TOP_FIVE", "guaranteed": False}
    assert set(calls)=={("male","T20"),("female","T20"),("male","ODI"),("female","ODI")}
    assert len(calls)==4
    assert body["qualified_production_model"] is False
    assert body["full_fantasy_calibrated"] is False


def test_readiness_artifact_failure_is_not_hidden(monkeypatch, tmp_path):
    module = load_handler(monkeypatch, tmp_path)
    monkeypatch.setattr(module.research_records, "owner_from_event", lambda event: "user")
    monkeypatch.setattr(module, "manifest", lambda gender, match_format: (_ for _ in ()).throw(RuntimeError("unavailable")))
    result = module.handler({"httpMethod": "GET", "pathParameters": {"proxy": "readiness"}}, None)
    body = json.loads(result["body"])
    assert result["statusCode"] == 503
    assert body["status"] == "DEPENDENCIES_NOT_READY"
    assert all(item["status"] == "ARTIFACT_CHECK_FAILED" for item in body["model_artifacts"].values())
    assert body["qualified_production_model"] is False


def test_public_specialist_health_is_explicit_and_not_calibration(monkeypatch, tmp_path):
    from gl_engine.intelligence import specialist_runtime
    module = load_handler(monkeypatch, tmp_path)
    monkeypatch.setattr(module, "manifest", lambda *_: {"status": module.EXPECTED})
    monkeypatch.setattr(specialist_runtime, "health", lambda _: {
        "worker_online": True, "cohorts": {"t20-male": {"status": "verified_bundle"}},
        "qualified_production_model": False,
    })
    event={"httpMethod":"GET", "pathParameters":{"proxy":"readiness"},
           "queryStringParameters":{"specialists":"1"}}
    body=json.loads(module.handler(event,None)["body"])
    assert body["specialist_worker"]["worker_online"] is True
    assert body["owner_authenticated"] is False
    assert body["qualified_production_model"] is False
