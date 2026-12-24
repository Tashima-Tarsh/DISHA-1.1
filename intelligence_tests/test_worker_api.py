"""HTTP/SQS worker contracts without AWS credentials or actual model inference."""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from gl_engine.intelligence.async_workers import S3JobStore, SimulationWorker
from gl_engine.intelligence.worker_api import job_status, process_sqs_event, submit_job
from intelligence_tests.test_async_workers import OTHER, OWNER, Queue, Store, analyze, model_objects, request


def test_submission_status_and_sqs_completion(monkeypatch):
    monkeypatch.setenv("SIMULATION_CODE_REVISION", "a" * 40)
    store, queue = Store(model_objects()[0]), Queue()
    job = submit_job(store, bucket="bucket", owner=OWNER, queue=queue, queue_url="memory://jobs", request=request())
    assert job_status(store, bucket="bucket", owner=OWNER, job_id=job["job_id"])["status"] == "QUEUED"
    assert job_status(store, bucket="bucket", owner=OTHER, job_id=job["job_id"])["status"] == "NOT_FOUND"
    envelope = json.loads(queue.messages[0]["MessageBody"])
    assert "request" not in envelope and envelope["owner"] == OWNER
    event = {"Records": [{"body": queue.messages[0]["MessageBody"], "receiptHandle": "one"}]}
    result = process_sqs_event(store, event, queue=queue, queue_url="memory://jobs", bucket="bucket",
                               batch_size=8, analyze=analyze, expected_source_sha256="a" * 64)
    assert result["status"] == "COMPLETED" and result["completed_trajectories"] == 24
    assert len(queue.messages) == 1, "Lambda SQS acknowledgement must not use delete_message"
    with pytest.raises(ValueError, match="source archive"):
        process_sqs_event(store, event, queue=queue, queue_url="memory://jobs", bucket="bucket",
                          batch_size=8, analyze=analyze, expected_source_sha256="b" * 64)


def test_sqs_worker_requires_immutable_configuration(monkeypatch, tmp_path):
    monkeypatch.setenv("SIMULATION_CODE_REVISION", "a" * 40)
    event = {"Records": [{"body": json.dumps({"job_id": "0" * 32, "owner": OWNER, "status": "QUEUED",
                                             "request_sha256": "a" * 64, "simulations": 24, "automatic_model_promotion": False})}]}
    with pytest.raises(ValueError, match="configuration"):
        process_sqs_event(None, event, queue=Queue(), queue_url="memory://jobs", output_root=str(tmp_path),
                          expected_source_sha256="a" * 64)
    with pytest.raises(ValueError, match="Exactly one"):
        process_sqs_event(None, {"Records": []}, queue=Queue(), queue_url="memory://jobs", expected_source_sha256="a" * 64)


def test_lambda_route_submits_without_running_simulation(monkeypatch):
    store, queue = Store(model_objects()[0]), Queue()
    for name, value in {"DATA_BUCKET": "bucket", "ARCHIVE_SHA": "a" * 64,
                        "MODEL_INVENTORY_KEY": "models/inventory.json", "SIMULATION_QUEUE_URL": "memory://jobs",
                        "SIMULATION_CODE_REVISION": "a" * 40}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr("boto3.client", lambda service: store if service == "s3" else queue)
    spec = importlib.util.spec_from_file_location("worker_route_test", Path(__file__).parents[1] / "infra/aws/research_runtime_handler.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    event = {"httpMethod": "POST", "pathParameters": {"proxy": "simulation/jobs"},
             "requestContext": {"authorizer": {"claims": {"sub": OWNER}}}, "body": json.dumps(request())}
    result = module.handler(event, None)
    assert result["statusCode"] == 202
    assert len(json.loads(result["body"])["job_id"]) == 32
    assert len(queue.messages) == 1
    assert not any(call["Key"].endswith("results/report.json") for call in store.puts)


def test_s3_model_manifest_and_artifact_bytes_are_enforced():
    objects, raw = model_objects()
    supplied = request()
    manifest = json.loads(raw)
    manifest["model"]["archive_sha256"] = "0" * 64
    raw = json.dumps(manifest, indent=2).encode()
    objects["models/v1/source/build/job/male/manifest.json"] = raw
    supplied["model"]["manifest_sha256"] = hashlib.sha256(raw).hexdigest()
    store = Store(objects)
    job_id = SimulationWorker.job_id(SimulationWorker.validate_request(supplied))
    queue = Queue()
    worker = SimulationWorker(queue=queue, queue_url="memory://jobs", store=S3JobStore(store, "bucket", OWNER, job_id),
                              batch_size=8, analyze=analyze)
    worker.submit(supplied)
    with pytest.raises(ValueError, match="checksum"):
        worker._execute(json.loads(queue.messages[0]["MessageBody"]))
    store.objects["models/v1/source/build/job/male/model.json"] = b"changed-model"
    manifest["model"]["archive_sha256"] = hashlib.sha256(b"changed-model").hexdigest()
    raw = json.dumps(manifest, indent=2).encode()
    store.objects["models/v1/source/build/job/male/manifest.json"] = raw
    supplied["model"]["manifest_sha256"] = hashlib.sha256(raw).hexdigest()
    job_id = SimulationWorker.job_id(SimulationWorker.validate_request(supplied))
    worker = SimulationWorker(queue=queue, queue_url="memory://jobs", store=S3JobStore(store, "bucket", OWNER, job_id),
                              batch_size=8, analyze=analyze)
    worker.submit(supplied)
    result = worker._execute(json.loads(queue.messages[-1]["MessageBody"]))
    assert result["completed_trajectories"] == 24
    assert all(call.get("IfNoneMatch") == "*" for call in store.puts
               if "/checkpoints/" in call["Key"] or "/results/" in call["Key"] or call["Key"].endswith("/configuration.json"))


def test_separate_worker_handler_forwards_queue_and_archive(monkeypatch):
    monkeypatch.setenv("SIMULATION_QUEUE_URL", "memory://jobs")
    monkeypatch.setenv("DATA_BUCKET", "bucket")
    monkeypatch.setenv("ARCHIVE_SHA", "a" * 64)
    monkeypatch.setenv("AWS_REGION", "ap-southeast-2")
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    spec = importlib.util.spec_from_file_location("simulation_worker_test", Path(__file__).parents[1] / "infra/aws/simulation_worker_handler.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    captured = {}
    monkeypatch.setattr(module, "process_sqs_event", lambda *args, **kwargs: captured.update(kwargs) or {"status": "COMPLETED"})
    event = {"Records": [{"body": "{}"}]}
    assert module.handler(event, None) == {"status": "COMPLETED"}
    assert captured["expected_source_sha256"] == "a" * 64
    assert captured["bucket"] == "bucket" and captured["queue_url"] == "memory://jobs"
    with pytest.raises(ValueError, match="exactly one"):
        module.handler({"Records": []}, None)
