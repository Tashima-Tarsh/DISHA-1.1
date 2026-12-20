"""Lambda portfolio request validation; no AWS calls."""
import importlib.util
import json
from pathlib import Path

import pytest


def test_lineup_portfolio_rejects_bad_controls_and_keeps_single_contract(monkeypatch):
    pytest.importorskip("boto3")
    monkeypatch.setenv("DATA_BUCKET", "test")
    monkeypatch.setenv("ARCHIVE_SHA", "test")
    handler_spec = importlib.util.spec_from_file_location(
        "portfolio_handler", Path(__file__).parents[1] / "infra/aws/research_runtime_handler.py"
    )
    handler = importlib.util.module_from_spec(handler_spec)
    handler_spec.loader.exec_module(handler)
    owner = "12345678-1234-1234-1234-123456789abc"
    payload = {
        "analysis_id": "0" * 32, "pool": [], "rules": {}, "mode": "GL",
        "ownership_weight": 10, "num_teams": 6,
    }
    event = {
        "httpMethod": "POST", "pathParameters": {"proxy": "lineup"},
        "requestContext": {"authorizer": {"claims": {"sub": owner}}},
        "body": json.dumps(payload),
    }
    # Validation occurs before any saved-analysis lookup, avoiding S3 in this test.
    response = handler.handler(event, None)
    assert response["statusCode"] == 400
    assert "1..5" in json.loads(response["body"])["error"]
