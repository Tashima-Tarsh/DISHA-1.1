"""Bounded worker release must not enable SQS before candidate readiness."""
import base64
import hashlib
import json
from io import BytesIO
from unittest.mock import Mock

import pytest

from infra.aws.deploy_simulation_worker import release


from gl_engine.intelligence import model_integrity


def integrity(monkeypatch):
    monkeypatch.setattr(model_integrity, "build_integrity",
                        lambda *args, **kwargs: {"schema": "disha.simulation-model-integrity.v1"})


def test_failed_worker_readiness_disables_mapping_and_restores_alias(monkeypatch):
    integrity(monkeypatch)
    raw = b"accepted-runtime-artifact"
    revision = "a" * 40
    sha = hashlib.sha256(raw).hexdigest()
    code_sha = base64.b64encode(bytes.fromhex(sha)).decode()
    s3 = Mock()
    s3.get_object.side_effect = [
        {"Body": BytesIO(json.dumps({"source_revision": revision, "artifact_sha256": sha}).encode())},
        {"Body": BytesIO(raw), "VersionId": "artifact-version"},
        {"Body": BytesIO(b'{"schema": "disha.simulation-model-integrity.v1"}')},
    ]
    runtime = {"Description": f"source={revision} artifact_sha256={sha} alias=prod",
               "Role": "arn:aws:iam::602322433189:role/runtime",
               "Environment": {"Variables": {"DATA_BUCKET": "bucket", "ARCHIVE_SHA": "a" * 64,
                                              "SIMULATION_CODE_REVISION": revision, "MODEL_INVENTORY_KEY": "inventory.json"}}}
    lam = Mock()
    lam.meta.region_name = "ap-southeast-2"
    lam.get_function_configuration.side_effect = [
        runtime,
        {},
        {"RevisionId": "latest"},
        {"RevisionId": "latest"},
        {"CodeSha256": code_sha, "Handler": "simulation_worker_handler.handler"},
    ]
    lam.get_alias.side_effect = [
        {"FunctionVersion": "1", "Description": "previous", "RevisionId": "old"},
        {"FunctionVersion": "2", "RevisionId": "new"},
    ]
    lam.update_function_configuration.return_value = {"RevisionId": "latest"}
    lam.update_function_code.return_value = {"RevisionId": "latest"}
    lam.publish_version.return_value = {"Version": "2"}
    lam.invoke.return_value = {"FunctionError": "Unhandled", "Payload": BytesIO(b"{}")}
    lam.list_event_source_mappings.return_value = {"EventSourceMappings": [{"UUID": "mapping"}]}
    sqs = Mock()
    sqs.create_queue.side_effect = [{"QueueUrl": "dlq-url"}, {"QueueUrl": "queue-url"}]
    sqs.get_queue_attributes.side_effect = [
        {"Attributes": {"QueueArn": "dlq-arn"}}, {"Attributes": {"QueueArn": "queue-arn"}},
        {"Attributes": {"VisibilityTimeout": "960"}}, {"Attributes": {"VisibilityTimeout": "960"}},
    ]
    with pytest.raises(RuntimeError, match="readiness"):
        release(s3=s3, sqs=sqs, lam=lam, iam=Mock(), revision=revision, bucket="bucket", function="worker")
    assert "Architectures" not in lam.update_function_configuration.call_args.kwargs
    assert lam.update_function_code.call_args.kwargs["RevisionId"] == "latest"
    assert lam.update_alias.call_args.kwargs["FunctionVersion"] == "1"
    assert lam.update_event_source_mapping.call_args.kwargs["Enabled"] is False
    assert lam.create_event_source_mapping.call_count == 0
    assert lam.put_function_concurrency.call_args.kwargs["ReservedConcurrentExecutions"] == 1
    assert all(call.kwargs["Key"].endswith("simulation-model-integrity.json")
               for call in s3.put_object.call_args_list)
    assert not any(call.kwargs["Key"].endswith("simulation-worker-deployment.json")
                   for call in s3.put_object.call_args_list)


def test_first_function_creation_refreshes_revision_before_publish(monkeypatch):
    integrity(monkeypatch)
    raw = b"accepted-runtime-artifact"
    revision = "a" * 40
    sha = hashlib.sha256(raw).hexdigest()
    s3 = Mock()
    s3.get_object.side_effect = [
        {"Body": BytesIO(json.dumps({"source_revision": revision, "artifact_sha256": sha}).encode())},
        {"Body": BytesIO(raw), "VersionId": "artifact-version"},
        {"Body": BytesIO(b'{"schema": "disha.simulation-model-integrity.v1"}')},
    ]
    runtime = {"Description": f"source={revision} artifact_sha256={sha} alias=prod",
               "Role": "arn:aws:iam::602322433189:role/runtime",
               "Environment": {"Variables": {"SIMULATION_CODE_REVISION": revision, "MODEL_INVENTORY_KEY": "inventory.json", "ARCHIVE_SHA": "a" * 64}}}
    from botocore.exceptions import ClientError
    missing = ClientError({"Error": {"Code": "ResourceNotFoundException"}}, "GetFunctionConfiguration")
    lam = Mock()
    lam.exceptions.ResourceNotFoundException = ClientError
    lam.meta.region_name = "ap-southeast-2"
    lam.get_function_configuration.side_effect = [runtime, missing, {"RevisionId": "service-assigned-revision"},
                                                {"CodeSha256": base64.b64encode(bytes.fromhex(sha)).decode(),
                                                 "Handler": "simulation_worker_handler.handler"}]
    lam.get_alias.side_effect = missing
    lam.create_function.return_value = {}
    lam.publish_version.return_value = {"Version": "1"}
    lam.invoke.return_value = {"Payload": BytesIO(json.dumps({"status": "WORKER_READY", "code_revision": revision}).encode())}
    lam.list_event_source_mappings.return_value = {"EventSourceMappings": []}
    sqs = Mock()
    sqs.create_queue.side_effect = [{"QueueUrl": "dlq-url"}, {"QueueUrl": "queue-url"}]
    sqs.get_queue_attributes.side_effect = [
        {"Attributes": {"QueueArn": "dlq-arn"}}, {"Attributes": {"QueueArn": "queue-arn"}},
        {"Attributes": {"VisibilityTimeout": "960"}}, {"Attributes": {"VisibilityTimeout": "960"}},
    ]
    release(s3=s3, sqs=sqs, lam=lam, iam=Mock(), revision=revision, bucket="bucket", function="worker")
    assert lam.create_function.call_args.kwargs["Architectures"] == ["x86_64"]
    assert lam.publish_version.call_args.kwargs["RevisionId"] == "service-assigned-revision"
