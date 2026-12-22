"""Contract checks for the repeatable public integration smoke runner."""
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_smoke_runner_is_present_and_has_safe_defaults():
    source = (ROOT / "scripts/smoke_public_workflow.py").read_text()
    assert "GRAND_LEAGUE_ENGINE_READY" in source
    assert "constraints_verified" in source
    assert "rank_probability" in source
    assert "enters a contest" in source and "never" in source
    assert "not 1 <= attempts <= 20" in source
    assert "/evidence/query" in source
    assert "FAISS_INDEX_FLAT_IP_COSINE" in source


def test_live_stage_throttle_matches_declared_small_browser_workload():
    template = json.loads((ROOT / "infra/aws/model-research-runtime.json").read_text())
    settings = template["Resources"]["Stage"]["Properties"]["MethodSettings"][0]
    assert settings["ThrottlingBurstLimit"] == 20
    assert settings["ThrottlingRateLimit"] == 10
    assert template["Resources"]["Handler"]["Properties"]["Code"]["S3Key"] == "runtime/v1/6054a5a73ddde6b657481d61f24995bbb6c34671/function.zip"


def test_public_app_stage_throttle_matches_serving_template():
    template = json.loads((ROOT / "infra/aws/frontend-auth.json").read_text())
    settings = template["Resources"]["ModelStage"]["Properties"]["MethodSettings"][0]
    assert settings["ThrottlingBurstLimit"] == 20
    assert settings["ThrottlingRateLimit"] == 10
