"""Owner-scoped submission, status and SQS execution for matchday jobs."""
import json
import os
from pathlib import Path
import re

from .async_workers import LocalJobStore, S3JobStore, SimulationWorker, digest
from .model_inventory import resolve_prefix
from .pipeline import analyze_fixture
from .research_records import OWNER, PUBLIC_OWNER


def _store(s3, bucket, owner, job_id, output_root):
    return LocalJobStore(Path(output_root) / owner / job_id, owner=owner) if s3 is None else S3JobStore(s3, bucket, owner, job_id)


def _revision():
    packaged = Path(__file__).parents[2] / "source_revision.json"
    if packaged.is_file():
        revision = json.loads(packaged.read_text())["source_revision"]
    else:
        revision = os.environ.get("SIMULATION_CODE_REVISION", "")
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("SIMULATION_CODE_REVISION must match the deployed immutable runtime")
    return revision


def submit_job(s3, *, queue, queue_url, owner, request, bucket=None, output_root="/tmp/disha-simulations",
               batch_size=128, analyze=None):
    request = SimulationWorker.validate_request(request)
    if request["code_revision"] != _revision():
        raise ValueError("Job code revision must match the deployed immutable runtime")
    if s3 is not None:
        from .pipeline import Fixture
        fixture = Fixture.model_validate(request["fixture"])
        model = request["model"]
        binding = resolve_prefix(s3, bucket, model["inventory_key"], gender=fixture.gender,
                                 match_format=fixture.format, source_sha256=model["source_sha256"])
        manifest_raw = s3.get_object(Bucket=bucket, Key=binding.prefix + "/manifest.json")["Body"].read(2_000_001)
        if binding.prefix != model["prefix"] or digest(manifest_raw) != model["manifest_sha256"]:
            raise ValueError("Submitted model binding is not in the evaluated inventory")
    job_id = SimulationWorker.job_id(request)
    worker = SimulationWorker(queue=queue, queue_url=queue_url, store=_store(s3, bucket, owner, job_id, output_root),
                              batch_size=batch_size, analyze=analyze_fixture if analyze is None else analyze)
    return worker.submit(request)


def job_status(s3, *, bucket=None, owner, job_id, output_root="/tmp/disha-simulations"):
    return _store(s3, bucket, owner, job_id, output_root).json("status.json", {"job_id": job_id, "status": "NOT_FOUND"})


def process_sqs_event(s3, event, *, queue, queue_url, bucket=None, output_root="/tmp/disha-simulations",
                      batch_size=128, analyze=None, expected_source_sha256=None, attempt_deadline_seconds=None):
    """Raise on a partial attempt so the SQS event-source mapping retries it."""
    if not isinstance(event, dict) or not isinstance(event.get("Records"), list) or len(event["Records"]) != 1:
        raise ValueError("Exactly one simulation SQS record required")
    body = json.loads(event["Records"][0]["body"])
    if set(body) != {"job_id", "owner", "status", "request_sha256", "simulations", "automatic_model_promotion"}:
        raise ValueError("Invalid simulation SQS envelope")
    owner = body["owner"]
    if not isinstance(owner, str) or not OWNER.fullmatch(owner) or owner == PUBLIC_OWNER:
        raise ValueError("Private simulation owner required")
    if body["status"] != "QUEUED" or body["automatic_model_promotion"] is not False:
        raise ValueError("SQS job state mismatch")
    job_id = body["job_id"]
    if not isinstance(job_id, str) or not re.fullmatch(r"[0-9a-f]{32}", job_id):
        raise ValueError("Invalid SQS job identity")
    store = _store(s3, bucket, owner, job_id, output_root)
    configuration = store.json("configuration.json")
    if not isinstance(configuration, dict) or configuration.get("owner") != owner:
        raise ValueError("Private job configuration unavailable")
    request = SimulationWorker.validate_request({key: value for key, value in configuration.items()
                                                 if key not in ("owner", "job_id", "request_sha256")})
    if (job_id != SimulationWorker.job_id(request) or configuration.get("job_id") != job_id
            or body["request_sha256"] != SimulationWorker.request_sha256(request)
            or configuration.get("request_sha256") != body["request_sha256"]):
        raise ValueError("SQS job identity mismatch")
    if request["code_revision"] != _revision() or request["model"]["source_sha256"] != expected_source_sha256:
        raise ValueError("Worker code or accepted source archive mismatch")
    if os.environ.get("SIMULATION_MODEL_INTEGRITY_KEY") != f"runtime/v1/{request['code_revision']}/simulation-model-integrity.json":
        raise ValueError("Worker model integrity binding mismatch")
    worker = SimulationWorker(queue=queue, queue_url=queue_url, store=store, batch_size=batch_size,
                              analyze=analyze_fixture if analyze is None else analyze,
                              attempt_deadline_seconds=attempt_deadline_seconds)
    # Lambda, not this handler, acknowledges successful SQS batches. A checkpoint
    # limit propagates for redrive/DLQ; it is never acknowledged as completed.
    return worker._execute(body)
