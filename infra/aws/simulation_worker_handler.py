"""SQS-only matchday worker; never mounted on the public HTTP API."""
import os
import boto3

from gl_engine.intelligence.worker_api import process_sqs_event

REGION = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "ap-southeast-2"
S3 = boto3.client("s3", region_name=REGION)
SQS = boto3.client("sqs", region_name=REGION)


def handler(event, context):
    if isinstance(event, dict) and event.get("source") == "disha.worker-deployment-readiness":
        return {"status": "WORKER_READY", "code_revision": os.environ.get("SIMULATION_CODE_REVISION"),
                "automatic_model_promotion": False, "predictive_validation": False}
    records = event.get("Records") if isinstance(event, dict) else None
    if not isinstance(records, list) or len(records) != 1:
        raise ValueError("Configure exactly one simulation SQS record per invocation")
    # The owner namespace is accepted only after its immutable configuration
    # matches the queued job ID and request digest.
    remaining = context.get_remaining_time_in_millis() / 1000 if context and hasattr(context, "get_remaining_time_in_millis") else 900
    return process_sqs_event(S3, event, queue=SQS, queue_url=os.environ["SIMULATION_QUEUE_URL"],
                             bucket=os.environ["DATA_BUCKET"], expected_source_sha256=os.environ["ARCHIVE_SHA"],
                             attempt_deadline_seconds=max(1, min(840, int(remaining) - 30)))
