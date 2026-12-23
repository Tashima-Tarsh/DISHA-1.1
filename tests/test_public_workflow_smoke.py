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


def test_smoke_rejects_frontend_drift_and_offline_worker():
    from unittest.mock import patch
    from scripts.smoke_public_workflow import run_smoke

    from unittest import TestCase
    case = TestCase()
    base = "https://example.invalid/api/model"
    revision = "a" * 40
    with patch("scripts.smoke_public_workflow.call", return_value=(200, {"source_revision": "b" * 40})):
        with case.assertRaisesRegex(AssertionError, "Frontend revision mismatch"):
            run_smoke(base, attempts=1, expected_revision=revision)
    responses = [
        (200, {"source_revision": revision}),
        (200, {"matches": []}),
        (200, {"status": "GRAND_LEAGUE_ENGINE_READY", "model_artifacts": {
            name: {"available": True} for name in ("male_T20", "female_T20", "male_ODI", "female_ODI")
        }}),
        (200, {"models": [{"id": "candidate"}], "specialist_worker": {"worker_online": False}}),
    ]
    with patch("scripts.smoke_public_workflow.call", side_effect=responses):
        with case.assertRaisesRegex(AssertionError, "Specialist worker offline"):
            run_smoke(base, attempts=1, expected_revision=revision)
