import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1] / "infra/aws"))


def test_research_analyst_route_requires_owner_and_valid_question(monkeypatch):
    monkeypatch.setenv("DATA_BUCKET", "test-bucket")
    monkeypatch.setenv("ARCHIVE_SHA", "a" * 64)
    from research_runtime_handler import handler
    event = {"httpMethod": "POST", "pathParameters": {"proxy": "ask"}, "body": json.dumps({"question": "What drives the model?"})}
    result = handler(event, None)
    assert result["statusCode"] == 403
    event["requestContext"] = {"authorizer": {"claims": {"sub": "00000000-0000-0000-0000-000000000001"}}}
    event["body"] = json.dumps({"question": "x", "unexpected": True})
    result = handler(event, None)
    assert result["statusCode"] == 400
