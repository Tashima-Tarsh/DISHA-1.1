import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1] / "infra/aws"))


def test_diagnostics_route_auth_and_invalid_key(monkeypatch):
    monkeypatch.setenv("DATA_BUCKET", "test-bucket")
    monkeypatch.setenv("ARCHIVE_SHA", "a" * 64)
    from research_runtime_handler import handler
    event = {"httpMethod": "GET", "pathParameters": {"proxy": "explainability"}}
    assert handler(event, None)["statusCode"] == 403
    event["requestContext"] = {"authorizer": {"claims": {"sub": "00000000-0000-0000-0000-000000000001"}}}
    event["queryStringParameters"] = {"key": "../private.json"}
    assert handler(event, None)["statusCode"] == 400
