"""Deploy the exact accepted runtime as a bounded SQS matchday worker.

This does not change model artifacts or production model selection. Existing
worker aliases are rollback points; failed readiness never enables SQS input.
"""
import argparse
import base64
import datetime
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = str(Path(__file__).resolve().parents[2])
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import boto3
from botocore.exceptions import ClientError

BUCKET = "disha-cricket-evidence-foundation-archive-wcey2ak5ftu1"
FUNCTION = "disha-cricket-simulation-worker"
QUEUE = "disha-simulation-jobs.fifo"
DLQ = "disha-simulation-jobs-dlq.fifo"

def _load_build_integrity():
    import importlib.util
    import types
    intel_dir = Path(REPO_ROOT) / "gl_engine" / "intelligence"
    for pkg_name in ("gl_engine", "gl_engine.intelligence"):
        if pkg_name not in sys.modules:
            pkg = types.ModuleType(pkg_name)
            pkg.__path__ = [str(Path(REPO_ROOT) / "gl_engine" if pkg_name == "gl_engine" else intel_dir)]
            sys.modules[pkg_name] = pkg
    for mod_name in ("model_inventory", "model_integrity"):
        full = f"gl_engine.intelligence.{mod_name}"
        if full not in sys.modules:
            spec = importlib.util.spec_from_file_location(full, str(intel_dir / f"{mod_name}.py"))
            mod = importlib.util.module_from_spec(spec)
            sys.modules[full] = mod
            spec.loader.exec_module(mod)
    return sys.modules["gl_engine.intelligence.model_integrity"].build_integrity
def queue(sqs, name, *, redrive=None):
    attributes = {"FifoQueue": "true", "ContentBasedDeduplication": "true",
                  "DeduplicationScope": "messageGroup", "FifoThroughputLimit": "perMessageGroupId",
                  "VisibilityTimeout": "960", "MessageRetentionPeriod": "345600"}
    if redrive:
        attributes["RedrivePolicy"] = json.dumps(redrive)
    try:
        url = sqs.create_queue(QueueName=name, Attributes=attributes,
                               tags={"Project": "DISHA-1.1", "Scope": "AsyncResearchSimulation"})["QueueUrl"]
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "QueueAlreadyExists":
            raise
        url = sqs.get_queue_url(QueueName=name)["QueueUrl"]
    arn = sqs.get_queue_attributes(QueueUrl=url, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
    sqs.set_queue_attributes(QueueUrl=url, Attributes=attributes)
    return url, arn


def _put_once(s3, bucket, key, data):
    try:
        s3.put_object(Bucket=bucket, Key=key, Body=data,
                      ContentType="application/json", IfNoneMatch="*")
    except ClientError as exc:
        if exc.response["Error"]["Code"] not in ("PreconditionFailed", "412"):
            raise
        return False
    return True


def _publish_integrity(s3, bucket, key, raw):
    # A retry may reuse only the exact canonical manifest for this revision.
    _put_once(s3, bucket, key, raw)
    if s3.get_object(Bucket=bucket, Key=key)["Body"].read(len(raw) + 1) != raw:
        raise RuntimeError("Simulation model integrity ledger readback mismatch")


def _record_deployment(s3, bucket, ledger):
    # CI can rebuild a different zip for the same Git revision. Preserve every version.
    key = (f"runtime/v1/{ledger['source_revision']}/workers/"
           f"{ledger['worker_alias_version']}/simulation-worker-deployment.json")
    if _put_once(s3, bucket, key, json.dumps(ledger, indent=2).encode()):
        return ledger
    existing = json.loads(s3.get_object(Bucket=bucket, Key=key)["Body"].read())
    if any(existing.get(k) != v for k, v in ledger.items()
           if k not in ("deployed_at", "previous_alias_version")):
        raise RuntimeError("Conflicting worker deployment receipt")
    return existing


def release(*, s3, sqs, lam, iam, revision, bucket=BUCKET, function=FUNCTION,
            runtime_function="disha-cricket-model-runtime-Handler-2WZtavKLnTpb"):
    provenance = json.loads(s3.get_object(Bucket=bucket, Key=f"runtime/v1/{revision}/provenance.json")["Body"].read())
    artifact_key = f"runtime/v1/{revision}/function.zip"
    response = s3.get_object(Bucket=bucket, Key=artifact_key)
    raw = response["Body"].read()
    sha = hashlib.sha256(raw).hexdigest()
    if provenance.get("source_revision") != revision or provenance.get("artifact_sha256") != sha:
        raise ValueError("Worker artifact provenance mismatch")
    expected_code = base64.b64encode(bytes.fromhex(sha)).decode()
    runtime = lam.get_function_configuration(FunctionName=runtime_function, Qualifier="prod")
    if runtime["Description"] != f"source={revision} artifact_sha256={sha} alias=prod":
        raise ValueError("HTTP runtime and worker must use the same accepted revision")
    if runtime["Environment"]["Variables"].get("SIMULATION_CODE_REVISION") != revision:
        raise ValueError("HTTP runtime lacks the accepted simulation revision binding")
    role = runtime["Role"]
    dlq_url, dlq_arn = queue(sqs, DLQ)
    queue_url, queue_arn = queue(sqs, QUEUE, redrive={"deadLetterTargetArn": dlq_arn, "maxReceiveCount": 8})
    for url in (queue_url, dlq_url):
        attributes = sqs.get_queue_attributes(QueueUrl=url, AttributeNames=["All"])["Attributes"]
        if attributes["VisibilityTimeout"] != "960":
            raise RuntimeError("Queue visibility must exceed the 900-second worker timeout")
    policy = {"Version": "2012-10-17", "Statement": [{"Effect": "Allow",
        "Action": ["sqs:SendMessage", "sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes", "sqs:GetQueueUrl"],
        "Resource": queue_arn}]}
    iam.put_role_policy(RoleName=role.rsplit("/", 1)[-1], PolicyName="SimulationQueueAccess", PolicyDocument=json.dumps(policy))
    inherited = runtime.get("Environment", {}).get("Variables", {})
    build_integrity = _load_build_integrity()
    integrity = build_integrity(s3, bucket, inventory_key=inherited["MODEL_INVENTORY_KEY"],
        source_sha256=inherited["ARCHIVE_SHA"], source_revision=revision)
    integrity_raw = json.dumps(integrity, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()
    integrity_digest = hashlib.sha256(integrity_raw).hexdigest()[:12]
    integrity_key = f"runtime/v1/{revision}/integrity/{integrity_digest}/simulation-model-integrity.json"
    _publish_integrity(s3, bucket, integrity_key, integrity_raw)
    environment = {key: inherited[key] for key in ("DATA_BUCKET", "ARCHIVE_SHA", "MODEL_INVENTORY_KEY",
                   "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS") if key in inherited}
    environment.update(SIMULATION_QUEUE_URL=queue_url, SIMULATION_CODE_REVISION=revision,
                       SIMULATION_MODEL_INTEGRITY_KEY=integrity_key)
    configuration = {"Runtime": "python3.11", "Role": role, "Handler": "simulation_worker_handler.handler",
                     "Timeout": 900, "MemorySize": 3008, "EphemeralStorage": {"Size": 2048},
                     "Environment": {"Variables": environment}, "Architectures": ["x86_64"]}
    code = {"S3Bucket": bucket, "S3Key": artifact_key}
    if response.get("VersionId"):
        code["S3ObjectVersion"] = response["VersionId"]
    previous = None
    try:
        previous = lam.get_alias(FunctionName=function, Name="prod")
    except lam.exceptions.ResourceNotFoundException:
        pass
    try:
        current_prod = None
        if previous and previous.get("Description") == f"source={revision} artifact_sha256={sha}":
            current_prod = lam.get_function_configuration(FunctionName=function, Qualifier="prod")
        if (current_prod and current_prod["CodeSha256"] == expected_code
                and all(current_prod.get(k) == v for k, v in configuration.items())):
            version = previous["FunctionVersion"]
        else:
            try:
                lam.get_function_configuration(FunctionName=function)
                update_configuration = {key: value for key, value in configuration.items() if key != "Architectures"}
                latest = lam.update_function_configuration(FunctionName=function, **update_configuration)
                lam.get_waiter("function_updated_v2").wait(FunctionName=function)
                current = lam.get_function_configuration(FunctionName=function)
                latest = lam.update_function_code(FunctionName=function, **code, RevisionId=current["RevisionId"])
            except lam.exceptions.ResourceNotFoundException:
                latest = lam.create_function(FunctionName=function, Description=f"source={revision} bounded matchday research",
                                             Code=code, Publish=False, **configuration)
            lam.get_waiter("function_updated_v2").wait(FunctionName=function)
            # CreateFunction may not expose the revision assigned by the service.
            latest = lam.get_function_configuration(FunctionName=function)
            version = lam.publish_version(FunctionName=function, CodeSha256=expected_code,
                                         RevisionId=latest["RevisionId"], Description=f"source={revision} artifact_sha256={sha}")["Version"]
            lam.get_waiter("function_active_v2").wait(FunctionName=function, Qualifier=version)
            if previous is None:
                lam.create_alias(FunctionName=function, Name="prod", FunctionVersion=version,
                                 Description=f"source={revision} artifact_sha256={sha}")
            else:
                lam.update_alias(FunctionName=function, Name="prod", FunctionVersion=version,
                                 Description=f"source={revision} artifact_sha256={sha}", RevisionId=previous["RevisionId"])
        lam.put_function_concurrency(FunctionName=function, ReservedConcurrentExecutions=1)
        ready = lam.invoke(FunctionName=function, Qualifier="prod", InvocationType="RequestResponse",
                           Payload=json.dumps({"source": "disha.worker-deployment-readiness"}).encode())
        result = json.loads(ready["Payload"].read())
        if ready.get("FunctionError") or result.get("status") != "WORKER_READY" or result.get("code_revision") != revision:
            raise RuntimeError("Worker readiness failed")
        mappings = [m for m in lam.list_event_source_mappings(EventSourceArn=queue_arn)["EventSourceMappings"]
                    if f":function:{function}" in m.get("FunctionArn", "")]
        values = {"FunctionName": function + ":prod", "Enabled": True,
                  "BatchSize": 1, "MaximumBatchingWindowInSeconds": 0,
                  "FunctionResponseTypes": ["ReportBatchItemFailures"]}
        if mappings:
            lam.update_event_source_mapping(UUID=mappings[0]["UUID"], **values)
        else:
            lam.create_event_source_mapping(EventSourceArn=queue_arn, **values)
        deployed = lam.get_function_configuration(FunctionName=function, Qualifier="prod")
        if deployed["CodeSha256"] != expected_code or deployed["Handler"] != configuration["Handler"]:
            raise RuntimeError("Worker code/config verification mismatch")
        ledger = {"source_revision": revision, "artifact_sha256": sha, "lambda_code_sha256": expected_code,
                  "worker_function": function, "worker_alias_version": version, "previous_alias_version": previous["FunctionVersion"] if previous else None,
                  "queue_url": queue_url, "queue_arn": queue_arn, "dlq_arn": dlq_arn, "reserved_concurrency": 1,
                  "timeout_seconds": 900, "max_receive_count": 8, "model_configuration_changed": False,
                  "model_integrity_key": integrity_key, "model_integrity_sha256": hashlib.sha256(integrity_raw).hexdigest(),
                  "automatic_model_promotion": False, "actual_contest_rank_calibrated": False,
                  "deployed_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
        return _record_deployment(s3, bucket, ledger)
    except Exception:
        if previous is not None:
            current = lam.get_alias(FunctionName=function, Name="prod")
            if current["FunctionVersion"] != previous["FunctionVersion"]:
                lam.update_alias(FunctionName=function, Name="prod", FunctionVersion=previous["FunctionVersion"],
                                 Description=previous["Description"], RevisionId=current["RevisionId"])
        mappings = lam.list_event_source_mappings(EventSourceArn=queue_arn, FunctionName=function)["EventSourceMappings"]
        for mapping in mappings:
            lam.update_event_source_mapping(UUID=mapping["UUID"], Enabled=False)
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--revision", required=True)
    parser.add_argument("--bucket", default=BUCKET)
    parser.add_argument("--function", default=FUNCTION)
    parser.add_argument("--region", default="ap-southeast-2")
    args = parser.parse_args()
    if len(args.revision) != 40 or any(c not in "0123456789abcdef" for c in args.revision):
        raise ValueError("Full Git SHA required")
    print(json.dumps(release(s3=boto3.client("s3", region_name=args.region), sqs=boto3.client("sqs", region_name=args.region),
        lam=boto3.client("lambda", region_name=args.region), iam=boto3.client("iam", region_name=args.region),
        revision=args.revision, bucket=args.bucket, function=args.function), indent=2))


if __name__ == "__main__":
    main()
