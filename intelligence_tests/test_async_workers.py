"""Async matchday contracts with in-memory S3/SQS and real model resolution."""
from io import BytesIO
import hashlib
import json

from botocore.exceptions import ClientError
import numpy as np
import pytest

from gl_engine.intelligence.async_workers import JobLimitReached, LocalJobStore, S3JobStore, SimulationWorker

OWNER = "12345678-1234-1234-1234-123456789abc"
OTHER = "abcdef12-1234-1234-1234-123456789abc"


class Queue:
    def __init__(self):
        self.messages = []

    def send_message(self, **kwargs):
        self.messages.append({**kwargs, "MessageId": str(len(self.messages) + 1)})
        return {"MessageId": self.messages[-1]["MessageId"]}


class Store:
    def __init__(self, objects=None):
        self.objects = dict(objects or {})
        self.puts = []

    def get_object(self, *, Bucket, Key, VersionId=None):
        if Key not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        raw = self.objects[Key]
        return {"ContentLength": len(raw), "Body": BytesIO(raw), "VersionId": VersionId or "v1"}

    def put_object(self, **kwargs):
        self.puts.append(kwargs)
        if kwargs.get("IfNoneMatch") == "*" and kwargs["Key"] in self.objects:
            raise ClientError({"Error": {"Code": "PreconditionFailed"}}, "PutObject")
        self.objects[kwargs["Key"]] = kwargs["Body"]

    def head_object(self, **kwargs):
        if kwargs["Key"] not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "HeadObject")


def model_objects():
    prefix = "models/v1/source/build/job/male"
    manifest = {"status": "DELIVERY_RESEARCH_ARTIFACT_VALIDATED_NOT_FULL_FANTASY_CERTIFICATION",
                "source_sha256": "a" * 64, "code_revision": "build",
                "model": {"gender": "male", "format": "T20", "archive_sha256": "b" * 64},
                "evidence": {"gender": "male", "format": "T20", "archive_sha256": "c" * 64}}
    raw = json.dumps(manifest, indent=2).encode()
    inventory = {"models": {f"{gender}_{fmt}": {
        "model_key": prefix + "/model.json", "evidence_key": prefix + "/evidence.json",
        "manifest_key": prefix + "/manifest.json", "spell_key": "models/policy.json"}
        for gender, fmt in (("male", "T20"), ("female", "T20"), ("male", "ODI"), ("female", "ODI"))}}
    inventory_raw = json.dumps(inventory).encode()
    integrity = {"schema": "disha.simulation-model-integrity.v1", "source_revision": "a" * 40,
        "source_sha256": "a" * 64, "inventory_key": "models/inventory.json",
        "inventory_sha256": hashlib.sha256(inventory_raw).hexdigest(),
        "model_selection_changed": False, "automatic_model_promotion": False, "models": {}}
    for name in inventory["models"]:
        integrity["models"][name] = {"prefix": prefix, "manifest_sha256": hashlib.sha256(raw).hexdigest(),
            "artifacts": {part: {"key": prefix + "/" + part + ".json", "version_id": "v1"}
                          for part in ("model", "evidence")}}
    model_raw = json.dumps({"archive_sha256": "b" * 64}).encode()
    evidence_raw = json.dumps({"archive_sha256": "c" * 64}).encode()
    for name in integrity["models"]:
        for part, content in (("model", model_raw), ("evidence", evidence_raw)):
            integrity["models"][name]["artifacts"][part].update(
                sha256=hashlib.sha256(content).hexdigest(), bytes=len(content))
    return {"models/inventory.json": inventory_raw, "runtime/v1/" + "a" * 40 + "/simulation-model-integrity.json": json.dumps(integrity).encode(),
        prefix + "/manifest.json": raw, prefix + "/model.json": model_raw, prefix + "/evidence.json": evidence_raw,
        "models/policy.json": b"unit-spell-policy"}, raw


def request(**updates):
    players = lambda side: [{"id": f"{side}{i}", "name": f"{side}{i}", "role": "BAT" if i < 6 else "BOWL"} for i in range(11)]
    _, manifest = model_objects()
    value = {"fixture": {"match_id": "fixture-1", "match_date": "2026-12-24", "gender": "male", "format": "T20",
                         "source": "caller-attested unit fixture", "team_a": players("a"), "team_b": players("b")},
             "simulations": 24, "seed": 42, "code_revision": "a" * 40,
             "model": {"inventory_key": "models/inventory.json", "source_sha256": "a" * 64,
                       "prefix": "models/v1/source/build/job/male", "manifest_sha256": hashlib.sha256(manifest).hexdigest()}}
    value.update(updates)
    return value


def analyze(fixture, *, n_sims, seed, **kwargs):
    ids = [player.id for player in fixture.team_a + fixture.team_b]
    return {"player_ids": ids, "joint_samples": np.random.default_rng(seed).normal(size=(n_sims, 22)).tolist(),
            "audited_innings": n_sims * 2, "model": {"format": fixture.format}, "historical_evidence": {},
            "rule_version": "unit", "coverage": "unit", "opportunity_estimates": {},
            "team_totals": {"A": [120] * n_sims, "B": [121] * n_sims},
            "wickets": {"A": [5] * n_sims, "B": [4] * n_sims},
            "scenario_intelligence": {"sample_count": n_sims, "calibrated": False,
                "scenarios": [{"id": f"{i:02d}", "count": 0, "match_count": 0, "event_count": 0}
                              for i in range(1, 51)],
                "player_opportunities": {}, "unavailable_scenarios": []}}


def make_worker(store=None, owner=OWNER, **kwargs):
    store = Store(model_objects()[0]) if store is None else store
    import os
    os.environ["SIMULATION_MODEL_INTEGRITY_KEY"] = "runtime/v1/" + "a" * 40 + "/simulation-model-integrity.json"
    os.environ["SIMULATION_CODE_REVISION"] = "a" * 40
    value = SimulationWorker.validate_request(request())
    job_id = SimulationWorker.job_id(value)
    return SimulationWorker(queue=Queue(), queue_url="memory://jobs", store=S3JobStore(store, "bucket", owner, job_id),
                            batch_size=8, analyze=analyze, **kwargs), value


def test_submission_is_idempotent_and_rejects_fallbacks(tmp_path):
    current, value = make_worker()
    job = current.submit(value)
    assert current.submit(value) == job
    assert len(current.queue.messages) == 1
    assert json.loads(current.queue.messages[0]["MessageBody"])["owner"] == OWNER
    with pytest.raises(ValueError, match="model binding"):
        current.submit({k: v for k, v in value.items() if k != "model"})
    with pytest.raises(ValueError, match="evaluated model"):
        current.submit(request(model=None))
    with pytest.raises(ValueError, match="code revision"):
        current.submit(request(code_revision="latest"))
    with pytest.raises(ValueError, match="Population"):
        current.submit(request(allow_population_prior="yes"))
    with pytest.raises(ValueError, match="private owner"):
        LocalJobStore(tmp_path, owner="0" * 8 + "-0000-0000-0000-000000000000")


def test_checkpoint_resume_reuses_real_batch_and_publishes_immutable_results():
    ticks = iter(range(1000))
    current, value = make_worker(clock=lambda: next(ticks))
    current.analyze = lambda *args, **kwargs: analyze(*args, **kwargs) if current.clock() is not None else None
    value["deadline_seconds"] = 2
    job = current.submit(value)
    envelope = json.loads(current.queue.messages[0]["MessageBody"])
    with pytest.raises(JobLimitReached, match="SQS retry"):
        current._execute(envelope)
    assert current.store.json("status.json")["checkpoint_batches"] == 1
    assert current.store.get("results/manifest.json") is None
    resumed = SimulationWorker(queue=current.queue, queue_url="memory://jobs", store=current.store,
                               batch_size=8, analyze=analyze, clock=lambda: 0)
    calls = []
    resumed.analyze = lambda *args, **kwargs: calls.append(kwargs["n_sims"]) or analyze(*args, **kwargs)
    manifest = resumed._execute(envelope)
    assert calls == [8, 8], "only uncompleted batches may run on recovery"
    assert manifest["status"] == "COMPLETED" and manifest["completed_trajectories"] == 24
    assert manifest["automatic_model_promotion"] is False and manifest["predictive_validation"] is False
    report = current.store.get("results/report.json")
    with pytest.raises(RuntimeError, match="immutable"):
        current.store.put("results/report.json", report + b" ", immutable=True)
    assert resumed._execute(envelope) == manifest
    assert calls == [8, 8]


def test_configuration_and_owner_mismatch_fail_closed():
    store = Store(model_objects()[0])
    current, value = make_worker(store=store)
    current.submit(value)
    envelope = json.loads(current.queue.messages[0]["MessageBody"])
    other, _ = make_worker(store=store, owner=OTHER)
    with pytest.raises(ValueError, match="configuration"):
        other._execute(envelope)
    store.objects[current.store.prefix + "configuration.json"] = b'{"different":true}'
    with pytest.raises(ValueError, match="fixture"):
        current._execute(envelope)


def test_runtime_cap_blocks_retry_after_saved_checkpoint():
    ticks = iter(range(1000))
    current, value = make_worker(clock=lambda: next(ticks))
    current.analyze = lambda *args, **kwargs: analyze(*args, **kwargs) if current.clock() is not None else None
    value.update(deadline_seconds=2, max_runtime_seconds=2)
    current.submit(value)
    with pytest.raises(JobLimitReached, match="SQS retry|DLQ"):
        current._execute(json.loads(current.queue.messages[0]["MessageBody"]))
    assert current.store.json("status.json")["status"] == "BLOCKED_RUNTIME_LIMIT"
    assert current.store.json("status.json")["retry_required"] is False


def test_tampered_checkpoint_fails_before_completion():
    ticks = iter(range(1000))
    current, value = make_worker(clock=lambda: next(ticks))
    current.analyze = lambda *args, **kwargs: analyze(*args, **kwargs) if current.clock() is not None else None
    value["deadline_seconds"] = 2
    current.submit(value)
    envelope = json.loads(current.queue.messages[0]["MessageBody"])
    with pytest.raises(JobLimitReached):
        current._execute(envelope)
    key = current.store.prefix + "checkpoints/batch-0.json"
    current.store.s3.objects[key] = current.store.s3.objects[key].replace(b'"audited_innings":16', b'"audited_innings":0')
    resumed = SimulationWorker(queue=current.queue, queue_url="memory://jobs", store=current.store, batch_size=8, analyze=analyze)
    with pytest.raises(ValueError, match="checksum"):
        resumed._execute(envelope)
    assert current.store.get("results/manifest.json") is None
