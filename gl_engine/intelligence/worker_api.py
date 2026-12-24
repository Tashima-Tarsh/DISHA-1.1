"""Lambda-facing submission and SQS execution for bounded simulation jobs."""
import json
from pathlib import Path

from .async_workers import SimulationWorker, canonical


def worker(s3, *, queue, queue_url, output_root="/tmp/disha-simulations", batch_size=1000):
    return SimulationWorker(queue=queue, queue_url=queue_url, output_root=output_root, batch_size=batch_size)


def submit_job(s3, *, queue, queue_url, request, output_root="/tmp/disha-simulations"):
    return worker(s3, queue=queue, queue_url=queue_url, output_root=output_root).submit(request)


def job_status(*, job_id, output_root="/tmp/disha-simulations"):
    root = Path(output_root) / job_id
    if not root.is_dir():
        return {"job_id": job_id, "status": "NOT_FOUND"}
    manifest = root / "manifest.json"
    if manifest.exists():
        return json.loads(manifest.read_text())
    configuration = root / "configuration.json"
    if configuration.exists():
        return {**json.loads(configuration.read_text()), "status": "QUEUED"}
    return {"job_id": job_id, "status": "NOT_FOUND"}


def process_sqs_event(s3, event, *, queue, queue_url, output_root="/tmp/disha-simulations"):
    if not isinstance(event, dict) or not isinstance(event.get("Records"), list) or len(event["Records"]) != 1:
        raise ValueError("Exactly one simulation SQS record required")
    record = event["Records"][0]
    body = json.loads(record["body"])
    worker = SimulationWorker(queue=queue, queue_url=queue_url, output_root=output_root)
    result = worker._execute(body)
    queue.delete_message(QueueUrl=queue_url, ReceiptHandle=record["receiptHandle"])
    return result
