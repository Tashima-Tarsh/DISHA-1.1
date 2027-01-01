from datetime import datetime, timezone, timedelta
import io
import json

import pytest
from gl_engine.intelligence import specialist_runtime as runtime
import importlib


def test_specialist_prefix_is_configurable_without_changing_default(monkeypatch):
    monkeypatch.setenv("SPECIALIST_PREFIX", "gl_research/runs/retraining/candidate/candidate-worker/")
    configured = importlib.reload(runtime)
    assert configured.PREFIX == "gl_research/runs/retraining/candidate/candidate-worker/"
    assert configured.LIVE_PREFIX.endswith("live/")
    monkeypatch.delenv("SPECIALIST_PREFIX")
    assert importlib.reload(runtime).PREFIX == "gl_research/runs/retraining/retrain-20261223-a975f3d-aws-full-v1/candidate-worker/"

NOW = datetime(2026, 12, 23, tzinfo=timezone.utc)
SCOPES = ("t20-male", "t20-female", "odi-male", "odi-female")


class Store:
    def __init__(self, heartbeat=NOW.isoformat()):
        self.objects = {runtime.LIVE_PREFIX+"heartbeat.json": {"updated_at": heartbeat}}
        for scope in SCOPES:
            self.objects[runtime.PREFIX+scope+"/receipt.json"] = {
                "scope": scope, "status": "real_post_cutoff_fixture_smoke",
                "manifest_sha256": "a"*64, "historical_loss": 1.2, "frequency_baseline": 1.5,
            }

    def get_object(self, *, Bucket, Key):
        from botocore.exceptions import ClientError
        if Key not in self.objects:
            raise ClientError({"Error":{"Code":"NoSuchKey"}}, "GetObject")
        data = json.dumps(self.objects[Key]).encode()
        return {"ContentLength":len(data), "Body":io.BytesIO(data)}


def test_health_reports_verified_cohorts_and_live_worker():
    health = runtime.health(Store(), now=NOW)
    assert health["worker_online"] is True
    assert set(health["cohorts"]) == set(SCOPES)
    assert all(item["status"] == "verified_bundle" and item["manifest_sha256"] == "a"*64
               for item in health["cohorts"].values())
    assert health["qualified_production_model"] is False


@pytest.mark.parametrize("timestamp", [(NOW-timedelta(seconds=46)).isoformat(),
                                     (NOW+timedelta(seconds=1)).isoformat(), "invalid", "2026-12-23"])
def test_faulty_heartbeat_never_reports_live(timestamp):
    assert runtime.health(Store(timestamp), now=NOW)["worker_online"] is False


def test_missing_and_inferior_receipts_are_not_available():
    store = Store()
    del store.objects[runtime.PREFIX+"odi-female/receipt.json"]
    store.objects[runtime.PREFIX+"t20-male/receipt.json"]["historical_loss"] = 2
    result = runtime.health(store, now=NOW)["cohorts"]
    assert result["odi-female"]["status"] == "verified_specialist_bundle_unavailable"
    assert result["t20-male"]["status"] == "historical_baseline_gate_failed"
