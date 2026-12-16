import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1] / "infra/aws"))


def test_provider_fixture_handler_requires_owner_and_valid_date(monkeypatch):
    monkeypatch.setenv("DATA_BUCKET", "test-bucket")
    monkeypatch.setenv("ARCHIVE_SHA", "a" * 64)

    from research_runtime_handler import handler
    event = {"httpMethod": "GET", "pathParameters": {"proxy": "provider-fixtures"},
             "queryStringParameters": {"date": "2026-12-16"}}
    result = handler(event, None)
    assert result["statusCode"] == 403
    event["requestContext"] = {"authorizer": {"claims": {"sub": "00000000-0000-0000-0000-000000000001"}}}
    event["queryStringParameters"] = {}
    result = handler(event, None)
    assert result["statusCode"] == 400
    assert "date" in result["body"]
