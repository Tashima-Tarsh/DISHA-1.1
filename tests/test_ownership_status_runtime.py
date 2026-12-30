"""The public ownership status must exist in the actual Lambda package contract."""
import json

from tests.test_runtime_readiness import load_handler


def test_public_lambda_ownership_status_is_uncalibrated(monkeypatch, tmp_path):
    module = load_handler(monkeypatch, tmp_path)
    result = module.handler({"httpMethod":"GET", "pathParameters":{"proxy":"ownership/estimation-status"}}, None)
    assert result["statusCode"] == 200
    body = json.loads(result["body"])
    assert body["status"] == "HERO11_HISTORICAL_OWNERSHIP_MODEL_ACTIVE"
    assert body["historical_model_active"] is True
    assert body["actual_ownership_calibrated"] is False
    assert module.handler({"httpMethod":"POST", "pathParameters":{"proxy":"ownership/estimation-status"}}, None)["statusCode"] == 404
